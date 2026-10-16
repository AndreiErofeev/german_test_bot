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

from backend.core.due import due_questions_stmt, pool_scopes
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
        .order_by(func.random())
        .limit(1)
    )
    unseen = (await session.execute(unseen_stmt)).scalar_one_or_none()

    # issue #27: a just-answered question shouldn't win the due bucket again
    # on the very next pick (a wrong answer resets its due_at to "now", so it
    # would otherwise dominate every non-unseen turn). Exclude the most
    # recently served practice question from the candidate set, unless doing
    # so would leave nothing else in the whole pool to serve.
    last_served_id = await session.scalar(
        select(Attempt.question_id)
        .where(Attempt.user_id == user_id, Attempt.mode == "practice")
        .order_by(Attempt.id.desc())
        .limit(1)
    )

    def due_stmt(exclude_last_served: bool):
        stmt = due_questions_stmt(user_id, scopes, now)
        if exclude_last_served and last_served_id is not None:
            stmt = stmt.where(Question.id != last_served_id)
        return stmt.order_by(SrsState.due_at.asc()).limit(1)

    due = (await session.execute(due_stmt(exclude_last_served=True))).scalar_one_or_none()

    if due is None and unseen is None and last_served_id is not None:
        # Nothing else anywhere in the pool (e.g. a single-question pool) -
        # fall back to re-serving the just-answered question rather than
        # starving the user.
        due = (await session.execute(due_stmt(exclude_last_served=False))).scalar_one_or_none()

    if unseen is None or due is None:
        return unseen if unseen is not None else due

    attempt_count = await session.scalar(
        select(func.count())
        .select_from(Attempt)
        .where(Attempt.user_id == user_id, Attempt.mode == "practice")
    )
    return unseen if attempt_count % NEW_QUESTION_EVERY == 0 else due


async def pick_next_due_question(
    session: AsyncSession,
    user_id: int,
    bundesland: str | None,
    now: datetime | None = None,
) -> Question | None:
    """Return the most overdue question of the user's due set, or None when none is due."""
    stmt = due_questions_stmt(user_id, pool_scopes(bundesland), now or datetime.now(tz=UTC))
    stmt = stmt.order_by(SrsState.due_at.asc()).limit(1)
    return (await session.execute(stmt)).scalar_one_or_none()
