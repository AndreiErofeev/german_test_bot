"""Practice-question selection.

Interleaves two buckets from the user's pool (general + their Bundesland):
questions with no srs_state row yet ("unseen"), and srs_state rows whose
due_at has passed ("due reviews", most overdue first). Neither bucket may
starve the other while both are non-empty — see NEW_QUESTION_EVERY below.
When both are empty, the other practised questions are served (lowest streak
first, then learned ones, oldest review first), so Home practice never ends
while the pool has questions.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.browse import pool_scopes
from backend.core.due import due_questions_stmt, due_queue_stmt
from backend.core.models import Attempt, Question, SrsState
from backend.core.question_status import LEARNED_STREAK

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
    scopes = pool_scopes(bundesland)

    reviewed_question_ids = select(SrsState.question_id).where(SrsState.user_id == user_id)

    unseen_stmt = (
        select(Question)
        .where(Question.scope.in_(scopes))
        .where(Question.id.not_in(reviewed_question_ids))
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

    due_stmt = due_questions_stmt(user_id, scopes, now)
    if last_served_id is not None:
        due_stmt = due_stmt.where(Question.id != last_served_id)
    due = (
        await session.execute(due_stmt.order_by(SrsState.due_at.asc()).limit(1))
    ).scalar_one_or_none()

    if due is None and unseen is None:
        return await _pick_not_due(session, user_id, scopes, last_served_id)

    if unseen is None or due is None:
        return unseen if unseen is not None else due

    attempt_count = await session.scalar(
        select(func.count())
        .select_from(Attempt)
        .where(Attempt.user_id == user_id, Attempt.mode == "practice")
    )
    return unseen if attempt_count % NEW_QUESTION_EVERY == 0 else due


async def _pick_not_due(
    session: AsyncSession, user_id: int, scopes: list[str], last_served_id: int | None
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
        .where(SrsState.user_id == user_id, Question.scope.in_(scopes))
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
    """Return the most overdue question of the user's due set, or None when none is due."""
    stmt = due_queue_stmt(user_id, pool_scopes(bundesland), now or datetime.now(tz=UTC)).limit(1)
    return (await session.execute(stmt)).scalar_one_or_none()
