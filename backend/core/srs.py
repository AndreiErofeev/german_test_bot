"""SM-2-lite spaced repetition (issue #7): pure date math + the DB upsert
that applies it after a practice answer.

``next_state`` is the pure transition function (no DB, no clock) — the
"date math" TDD'd first. ``record_review`` wraps it against the DB, called
by ``backend.bot.handlers.practice.handle_answer`` inside the same
transaction as the ``Attempt`` insert.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import SrsState

INITIAL_EASE = 2.5
MIN_EASE = 1.3
EASE_DROP = 0.2  # subtracted from ease on a wrong answer
FIRST_INTERVAL = 1  # days, after the 1st correct
SECOND_INTERVAL = 6  # days, after the 2nd consecutive correct


def next_state(
    ease: float, interval_days: int, reps: int, is_correct: bool
) -> tuple[float, int, int]:
    """Return (new_ease, new_interval_days, new_reps).

    Correct: reps increments, ease is unchanged (it only drops on a wrong
    answer), interval is FIRST_INTERVAL/SECOND_INTERVAL for the 1st/2nd
    consecutive correct, else grows by the ease factor.
    Wrong: reps resets to 0, ease drops by EASE_DROP (floored at MIN_EASE),
    interval resets to 0 (due immediately).
    """
    if is_correct:
        new_reps = reps + 1
        if new_reps == 1:
            new_interval = FIRST_INTERVAL
        elif new_reps == 2:
            new_interval = SECOND_INTERVAL
        else:
            new_interval = round(interval_days * ease)
        return ease, new_interval, new_reps

    new_ease = max(MIN_EASE, ease - EASE_DROP)
    return new_ease, 0, 0


async def record_review(
    session: AsyncSession,
    user_id: int,
    question_id: int,
    is_correct: bool,
    now: datetime | None = None,
) -> None:
    """Upsert the (user, question) srs_state row with the next SM-2-lite state.

    A never-reviewed pair starts from (INITIAL_EASE, 0, 0). Does not commit —
    the caller owns the transaction (see backend.bot.handlers.practice).
    """
    now = now or datetime.now(tz=UTC)

    result = await session.execute(
        select(SrsState).where(SrsState.user_id == user_id, SrsState.question_id == question_id)
    )
    state = result.scalar_one_or_none()
    ease, interval_days, reps = (
        (state.ease, state.interval_days, state.reps) if state is not None else (INITIAL_EASE, 0, 0)
    )

    new_ease, new_interval_days, new_reps = next_state(ease, interval_days, reps, is_correct)

    if state is None:
        state = SrsState(user_id=user_id, question_id=question_id)
        session.add(state)

    state.ease = new_ease
    state.interval_days = new_interval_days
    state.reps = new_reps
    state.due_at = now + timedelta(days=new_interval_days)
    state.last_reviewed_at = now

    await session.flush()
