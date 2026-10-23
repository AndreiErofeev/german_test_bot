"""Practice-question selection.

Interleaves two buckets from the user's pool (general + their Bundesland):
questions with no srs_state row yet ("unseen"), and srs_state rows whose
due_at has passed ("due reviews", most overdue first). Neither bucket may
starve the other while both are non-empty — see NEW_QUESTION_EVERY below.
When both are empty, the other practised questions are served (lowest streak
first, then learned ones, oldest review first), so Home practice ends only
when the pool is empty or every pool question is capped (below).

Every source skips a question that already has DAILY_PRACTICE_LIMIT practice
answers on the current Europe/Berlin day (see capped_question_ids).
"""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berlin_time import BERLIN_TZ
from backend.core.browse import pool_scopes
from backend.core.due import due_questions_stmt, due_queue_stmt
from backend.core.models import Attempt, Question, QuestionMark, SrsState
from backend.core.question_status import LEARNED_STREAK

# Interleave policy: every NEW_QUESTION_EVERY-th practice attempt serves an
# unseen question (when one is available); the rest serve the most-overdue
# review. `n` (count of the user's practice attempts) increments on every
# answer, so the branch alternates over a session and neither bucket starves
# as long as both are non-empty.
NEW_QUESTION_EVERY = 4

DAILY_PRACTICE_LIMIT = 3


def _berlin_day_bounds(now: datetime) -> tuple[datetime, datetime]:
    """Return the UTC start and end (exclusive) of the Europe/Berlin day of `now`."""
    today = now.astimezone(BERLIN_TZ).date()
    day_start = datetime.combine(today, time(0), tzinfo=BERLIN_TZ).astimezone(UTC)
    next_day_start = datetime.combine(
        today + timedelta(days=1), time(0), tzinfo=BERLIN_TZ
    ).astimezone(UTC)
    return day_start, next_day_start


async def capped_question_ids(session: AsyncSession, user_id: int, now: datetime) -> set[int]:
    """Return the ids of questions with DAILY_PRACTICE_LIMIT or more practice answers
    on the Europe/Berlin day of `now`. Exam answers do not count.

    A soft limit: it is checked when a question is served, not when an answer
    is saved, so a 4th answer to a question already on screen is still recorded.

    Args:
        session: the DB session.
        user_id: the user whose answers count.
        now: a timezone-aware moment in the day to check; a naive one raises ValueError.
    """
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    day_start, next_day_start = _berlin_day_bounds(now)
    stmt = (
        select(Attempt.question_id)
        .where(
            Attempt.user_id == user_id,
            Attempt.mode == "practice",
            Attempt.answered_at >= day_start,
            Attempt.answered_at < next_day_start,
        )
        .group_by(Attempt.question_id)
        .having(func.count() >= DAILY_PRACTICE_LIMIT)
    )
    return set((await session.scalars(stmt)).all())


async def pick_next_question(
    session: AsyncSession,
    user_id: int,
    bundesland: str | None,
    now: datetime | None = None,
) -> Question | None:
    """Return the next practice question from the user's pool.

    Pool = the 300 general questions + the user's chosen Bundesland's 10 (or
    just the 300 if no Bundesland is set yet, which shouldn't happen post
    onboarding but is handled defensively).
    """
    now = now or datetime.now(tz=UTC)
    scopes = pool_scopes(bundesland)

    capped = await capped_question_ids(session, user_id, now)
    reviewed_question_ids = select(SrsState.question_id).where(SrsState.user_id == user_id)

    unseen_stmt = (
        select(Question)
        .where(Question.scope.in_(scopes))
        .where(Question.id.not_in(reviewed_question_ids))
        .where(Question.id.not_in(capped))
        .order_by(func.random())
        .limit(1)
    )
    unseen = (await session.execute(unseen_stmt)).scalar_one_or_none()

    # A just-answered question shouldn't win the due bucket again on the very
    # next pick (a wrong answer resets its due_at to "now", so it would
    # otherwise dominate every non-unseen turn). It comes back only when
    # nothing else in the whole pool is left (see _pick_not_due).
    last_served_id = await session.scalar(
        select(Attempt.question_id)
        .where(Attempt.user_id == user_id, Attempt.mode == "practice")
        .order_by(Attempt.id.desc())
        .limit(1)
    )

    due_stmt = due_questions_stmt(user_id, scopes, now).where(Question.id.not_in(capped))
    if last_served_id is not None:
        due_stmt = due_stmt.where(Question.id != last_served_id)
    due = (
        await session.execute(due_stmt.order_by(SrsState.due_at.asc()).limit(1))
    ).scalar_one_or_none()

    if due is None and unseen is None:
        return await _pick_not_due(session, user_id, scopes, last_served_id, capped)

    if unseen is None or due is None:
        return unseen if unseen is not None else due

    attempt_count = await session.scalar(
        select(func.count())
        .select_from(Attempt)
        .where(Attempt.user_id == user_id, Attempt.mode == "practice")
    )
    return unseen if attempt_count % NEW_QUESTION_EVERY == 0 else due


async def _pick_not_due(
    session: AsyncSession,
    user_id: int,
    scopes: list[str],
    last_served_id: int | None,
    capped: set[int],
) -> Question | None:
    """Lowest streak first, learned ones (capped streak) by oldest review; the
    just-answered question only when nothing else is left.
    """
    order = [
        func.least(SrsState.reps, LEARNED_STREAK),
        SrsState.last_reviewed_at.asc().nulls_first(),
        Question.id,
    ]
    if last_served_id is not None:
        order.insert(0, Question.id == last_served_id)  # False sorts first
    stmt = (
        select(Question)
        .join(SrsState, SrsState.question_id == Question.id)
        .where(
            SrsState.user_id == user_id,
            Question.scope.in_(scopes),
            Question.id.not_in(capped),
        )
        .order_by(*order)
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def pick_next_due_question(
    session: AsyncSession,
    user_id: int,
    bundesland: str | None,
    now: datetime | None = None,
) -> Question | None:
    """Return the most overdue due question under the daily limit, or None when none is left."""
    now = now or datetime.now(tz=UTC)
    capped = await capped_question_ids(session, user_id, now)
    stmt = (
        due_queue_stmt(user_id, pool_scopes(bundesland), now)
        .where(Question.id.not_in(capped))
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def pick_next_saved_question(
    session: AsyncSession,
    user_id: int,
    bundesland: str | None,
    now: datetime | None = None,
) -> Question | None:
    """Return the next question of today's saved round, or None when it is over.

    The round = the user's saved questions in their pool (general + their
    Bundesland) with no correct practice answer on the
    current Europe/Berlin day and under the daily limit. Least recently answered
    first (never answered first), ties by question id. Nothing is stored: the
    round is derived from the saved set and today's answers.
    """
    now = now or datetime.now(tz=UTC)
    day_start, next_day_start = _berlin_day_bounds(now)
    capped = await capped_question_ids(session, user_id, now)
    correct_today = (
        select(Attempt.question_id)
        .where(
            Attempt.user_id == user_id,
            Attempt.mode == "practice",
            Attempt.is_correct.is_(True),
            Attempt.answered_at >= day_start,
            Attempt.answered_at < next_day_start,
        )
        .scalar_subquery()
    )
    last_answered = (
        select(Attempt.question_id, func.max(Attempt.answered_at).label("last_at"))
        .where(Attempt.user_id == user_id, Attempt.mode == "practice")
        .group_by(Attempt.question_id)
        .subquery()
    )
    stmt = (
        select(Question)
        .join(QuestionMark, QuestionMark.question_id == Question.id)
        .outerjoin(last_answered, last_answered.c.question_id == Question.id)
        .where(
            QuestionMark.user_id == user_id,
            Question.scope.in_(pool_scopes(bundesland)),
            Question.id.not_in(capped),
            Question.id.not_in(correct_today),
        )
        .order_by(last_answered.c.last_at.asc().nulls_first(), Question.id)
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()
