"""Spaced repetition: the pure step rule (``next_state``) and the DB upsert
that applies it after a practice answer (``record_review``).

A correct answer adds one step to the streak (``reps``), at most once per
Europe/Berlin calendar day. Steps 1 and 2 are due at the start of the next
Berlin day; step ``LEARNED_STREAK`` is due in ``LEARNED_INTERVAL`` days; later
steps grow the interval by the ease factor. A wrong answer resets the streak
on any day, drops the ease and is due at once.

``last_reviewed_at`` is the time of the last state change (a step or a wrong
answer). A correct answer on the day of the last step changes nothing. After a
wrong answer the streak is 0, so the next correct answer always steps.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berlin_time import BERLIN_TZ
from backend.core.models import SrsState
from backend.core.question_status import LEARNED_STREAK, QuestionProgress, question_progress

INITIAL_EASE = 2.5
MIN_EASE = 1.3
EASE_DROP = 0.2  # subtracted from ease on a wrong answer
LEARNED_INTERVAL = 3  # days, after the step that makes the question learned


@dataclass(frozen=True)
class SrsValues:
    ease: float
    interval_days: int
    reps: int
    due_at: datetime
    last_reviewed_at: datetime | None


def _berlin_date(moment: datetime):
    return moment.astimezone(BERLIN_TZ).date()


def _next_berlin_day_start(now: datetime) -> datetime:
    next_day = _berlin_date(now) + timedelta(days=1)
    return datetime.combine(next_day, time(0), tzinfo=BERLIN_TZ).astimezone(UTC)


def next_state(current: SrsValues | None, is_correct: bool, now: datetime) -> SrsValues:
    """Return the state after one practice answer.

    Args:
        current: the state before the answer, or None for a never-practised question.
        is_correct: whether the answer is correct.
        now: the answer time (timezone-aware).
    """
    if current is None:
        current = SrsValues(INITIAL_EASE, 0, 0, now, None)

    if not is_correct:
        return SrsValues(max(MIN_EASE, current.ease - EASE_DROP), 0, 0, now, now)

    stepped_today = (
        current.reps > 0
        and current.last_reviewed_at is not None
        and _berlin_date(current.last_reviewed_at) == _berlin_date(now)
    )
    if stepped_today:
        return current

    reps = current.reps + 1
    if reps < LEARNED_STREAK:
        return SrsValues(current.ease, 1, reps, _next_berlin_day_start(now), now)
    if reps == LEARNED_STREAK:
        interval = LEARNED_INTERVAL
    else:
        interval = round(current.interval_days * current.ease)
    return SrsValues(current.ease, interval, reps, now + timedelta(days=interval), now)


async def record_review(
    session: AsyncSession,
    user_id: int,
    question_id: int,
    is_correct: bool,
    now: datetime | None = None,
) -> None:
    """Upsert the (user, question) srs_state row with the state after one practice answer.

    Does not commit; the caller owns the transaction.
    """
    now = now or datetime.now(tz=UTC)

    state = await session.scalar(
        select(SrsState).where(SrsState.user_id == user_id, SrsState.question_id == question_id)
    )
    current = (
        SrsValues(state.ease, state.interval_days, state.reps, state.due_at, state.last_reviewed_at)
        if state is not None
        else None
    )
    new = next_state(current, is_correct, now)

    if state is None:
        state = SrsState(user_id=user_id, question_id=question_id)
        session.add(state)

    state.ease = new.ease
    state.interval_days = new.interval_days
    state.reps = new.reps
    state.due_at = new.due_at
    state.last_reviewed_at = new.last_reviewed_at

    await session.flush()


async def load_progress(session: AsyncSession, user_id: int, question_id: int) -> QuestionProgress:
    """Return the status and progress circles of one question for the user."""
    reps = await session.scalar(
        select(SrsState.reps).where(
            SrsState.user_id == user_id, SrsState.question_id == question_id
        )
    )
    return question_progress(reps)
