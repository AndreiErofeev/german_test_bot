"""Practice-question selection (issue #7 SM-2-lite).

Interleaves two buckets from the user's pool (general + their Bundesland):
questions with no srs_state row yet ("unseen"), and srs_state rows whose
due_at has passed ("due reviews", most overdue first). Neither bucket may
starve the other while both are non-empty — see NEW_QUESTION_EVERY below.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import Attempt, Question, SrsState

# Interleave policy: every NEW_QUESTION_EVERY-th practice attempt serves an
# unseen question (when one is available); the rest serve the most-overdue
# review. `n` (count of the user's practice attempts) increments on every
# answer, so the branch alternates over a session and neither bucket starves
# as long as both are non-empty.
NEW_QUESTION_EVERY = 4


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
    scopes = ["general"]
    if bundesland:
        scopes.append(bundesland)

    reviewed_question_ids = select(SrsState.question_id).where(SrsState.user_id == user_id)

    unseen_stmt = (
        select(Question)
        .where(Question.scope.in_(scopes))
        .where(Question.id.not_in(reviewed_question_ids))
        .order_by(Question.scope, Question.catalog_number)
        .limit(1)
    )
    unseen = (await session.execute(unseen_stmt)).scalar_one_or_none()

    due_stmt = (
        select(Question)
        .join(SrsState, SrsState.question_id == Question.id)
        .where(
            SrsState.user_id == user_id,
            Question.scope.in_(scopes),
            SrsState.due_at <= now,
        )
        .order_by(SrsState.due_at.asc())
        .limit(1)
    )
    due = (await session.execute(due_stmt)).scalar_one_or_none()

    if unseen is None or due is None:
        return unseen if unseen is not None else due

    attempt_count = await session.scalar(
        select(func.count())
        .select_from(Attempt)
        .where(Attempt.user_id == user_id, Attempt.mode == "practice")
    )
    return unseen if attempt_count % NEW_QUESTION_EVERY == 0 else due
