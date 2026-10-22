"""Mini App dashboard aggregation (issue #10, design §4/§6).

`build_dashboard` composes the user's pool (300 general + their Bundesland's
10 questions, or just the 300 if unset — same pool `practice_selection` and
`exam` draw from), their SRS/attempt history, and the pure readiness model
in `backend.core.readiness` into one `Dashboard`. See
`backend.api.routes.dashboard` for the exact JSON contract served from it.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

import sqlalchemy as sa
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berlin_time import BERLIN_TZ
from backend.core.browse import pool_scopes
from backend.core.due import due_questions_stmt
from backend.core.models import Attempt, Question, SrsState, User
from backend.core.practice_selection import capped_question_ids
from backend.core.readiness import compute_readiness

# Recent-accuracy window (design §6): fraction correct over the user's last
# N attempts, any mode.
RECENT_ATTEMPTS_WINDOW = 50

# Weakest-questions list: pool questions the user answered wrong at least
# once (QA 2026-10-02 #2), capped to this many entries.
MAX_WEAKEST = 5

TEXT_TRUNCATE = 80


@dataclass(frozen=True)
class MasteryEntry:
    """One mastery bar. `topic` is `None` for the whole-pool fallback entry
    (today's reality: `Question.topic` is unset catalog-wide) or when a pool
    question itself has no topic; grouping is otherwise per `Question.topic`.
    `mastery` is the accuracy (0.0 if never attempted) over all-time attempts
    on this group's questions; `total` is the group's pool size. `attempted`
    counts distinct questions tried — not attempts — so the rendered
    "{attempted}/{total}" label can never exceed `total` under SRS re-reviews.
    """

    topic: str | None
    mastery: float
    attempted: int
    total: int


@dataclass(frozen=True)
class WeakQuestion:
    catalog_number: int
    scope: str
    text_de: str


@dataclass(frozen=True)
class Dashboard:
    readiness: float
    streak_days: int
    due_count: int
    pool_size: int
    mastery: list[MasteryEntry]
    weakest_questions: list[WeakQuestion]
    # Exposed on the dataclass (not the API payload - see
    # backend.api.routes.dashboard) so the readiness inputs are directly
    # unit-testable rather than only observable through the blended score.
    coverage: float
    recent_accuracy: float
    # True if the user has ever answered a question, any mode (issue #20,
    # UX review F7): the Mini App's cold-start signal to show an encouraging
    # empty state instead of a demoralizing 0% readiness hero.
    has_attempts: bool
    # Pool questions with at least one practice attempt (Home progress bar).
    explored_count: int


def _truncate(text: str, limit: int = TEXT_TRUNCATE) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def compute_streak(attempt_dates: set[date], today: date) -> int:
    """Consecutive calendar days (Europe/Berlin) with >=1 attempt, counting back from
    `today` (or from yesterday if nothing lands today yet); 0 if neither
    today nor yesterday has an attempt.
    """
    if today in attempt_dates:
        day = today
    elif (today - timedelta(days=1)) in attempt_dates:
        day = today - timedelta(days=1)
    else:
        return 0

    streak = 0
    while day in attempt_dates:
        streak += 1
        day -= timedelta(days=1)
    return streak


async def build_dashboard(
    session: AsyncSession, user: User, now: datetime | None = None
) -> Dashboard:
    now = now or datetime.now(tz=UTC)
    scopes = pool_scopes(user.bundesland)

    pool_rows = (
        await session.execute(
            select(Question.id, Question.topic).where(Question.scope.in_(scopes))
        )
    ).all()
    pool_ids = [row.id for row in pool_rows]
    pool_size = len(pool_ids)

    coverage_count = 0
    due_count = 0
    explored_count = 0
    if pool_ids:
        explored_count = await session.scalar(
            select(func.count(func.distinct(Attempt.question_id))).where(
                Attempt.user_id == user.id,
                Attempt.mode == "practice",
                Attempt.question_id.in_(pool_ids),
            )
        )
        coverage_count = await session.scalar(
            select(func.count())
            .select_from(SrsState)
            .where(SrsState.user_id == user.id, SrsState.question_id.in_(pool_ids))
        )
        # Questions capped today are left out: due practice does not serve them.
        capped = await capped_question_ids(session, user.id, now)
        due_stmt = due_questions_stmt(user.id, scopes, now).where(Question.id.not_in(capped))
        due_count = await session.scalar(select(func.count()).select_from(due_stmt.subquery()))
    coverage = (coverage_count or 0) / pool_size if pool_size else 0.0

    recent_results = (
        (
            await session.execute(
                select(Attempt.is_correct)
                .where(Attempt.user_id == user.id)
                .order_by(Attempt.answered_at.desc())
                .limit(RECENT_ATTEMPTS_WINDOW)
            )
        )
        .scalars()
        .all()
    )
    recent_accuracy = (
        sum(recent_results) / len(recent_results) if recent_results else 0.0
    )

    readiness = compute_readiness(coverage=coverage, recent_accuracy=recent_accuracy)

    answered_ats = (
        (
            await session.execute(
                select(Attempt.answered_at).where(Attempt.user_id == user.id)
            )
        )
        .scalars()
        .all()
    )
    attempt_dates = {answered_at.astimezone(BERLIN_TZ).date() for answered_at in answered_ats}
    streak_days = compute_streak(attempt_dates, now.astimezone(BERLIN_TZ).date())

    mastery: list[MasteryEntry] = []
    if pool_ids:
        correct_case = sa.case((Attempt.is_correct, 1), else_=0)
        mastery_stmt = (
            select(
                Question.topic,
                func.count(func.distinct(Question.id)).label("total"),
                func.count(Attempt.id).label("attempted"),
                func.count(func.distinct(Attempt.question_id)).label("attempted_questions"),
                func.coalesce(func.sum(correct_case), 0).label("correct"),
            )
            .select_from(Question)
            .outerjoin(
                Attempt,
                (Attempt.question_id == Question.id) & (Attempt.user_id == user.id),
            )
            .where(Question.id.in_(pool_ids))
            .group_by(Question.topic)
        )
        mastery_rows = (await session.execute(mastery_stmt)).all()
        mastery = sorted(
            (
                MasteryEntry(
                    topic=row.topic,
                    mastery=(row.correct / row.attempted) if row.attempted else 0.0,
                    attempted=row.attempted_questions,
                    total=row.total,
                )
                for row in mastery_rows
            ),
            key=lambda entry: (entry.topic is None, entry.topic or ""),
        )

    weakest_questions: list[WeakQuestion] = []
    if pool_ids:
        correct_case = sa.case((Attempt.is_correct, 1), else_=0)
        weak_stmt = (
            select(
                Question.catalog_number,
                Question.scope,
                Question.text_de,
                func.count(Attempt.id).label("attempts"),
                func.coalesce(func.sum(correct_case), 0).label("correct"),
            )
            .select_from(Question)
            .join(Attempt, (Attempt.question_id == Question.id) & (Attempt.user_id == user.id))
            .where(Question.id.in_(pool_ids))
            .group_by(Question.id)
            .having(func.coalesce(func.sum(correct_case), 0) < func.count(Attempt.id))
        )
        weak_rows = (await session.execute(weak_stmt)).all()
        ranked = sorted(
            weak_rows,
            key=lambda row: (row.correct / row.attempts, -(row.attempts - row.correct)),
        )
        weakest_questions = [
            WeakQuestion(
                catalog_number=row.catalog_number,
                scope=row.scope,
                text_de=_truncate(row.text_de),
            )
            for row in ranked[:MAX_WEAKEST]
        ]

    return Dashboard(
        readiness=readiness,
        streak_days=streak_days,
        due_count=due_count or 0,
        pool_size=pool_size,
        mastery=mastery,
        weakest_questions=weakest_questions,
        coverage=coverage,
        recent_accuracy=recent_accuracy,
        has_attempts=bool(answered_ats),
        explored_count=explored_count or 0,
    )
