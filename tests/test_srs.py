"""backend.core.srs: pure SM-2-lite date math (``next_state``) + the
``record_review`` DB upsert (issue #7). ``next_state`` tests come first and
need no DB/clock — that's the "date math" the ticket calls out for TDD.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from backend.core.models import Question, SrsState, User
from backend.core.srs import (
    EASE_DROP,
    FIRST_INTERVAL,
    INITIAL_EASE,
    MIN_EASE,
    SECOND_INTERVAL,
    next_state,
    record_review,
)

# --- next_state (pure, no DB, no clock) ---------------------------------------


def test_first_correct_answer_sets_first_interval_and_one_rep():
    ease, interval_days, reps = next_state(INITIAL_EASE, 0, 0, is_correct=True)
    assert (ease, interval_days, reps) == (INITIAL_EASE, FIRST_INTERVAL, 1)


def test_second_consecutive_correct_answer_sets_second_interval():
    ease, interval_days, reps = next_state(INITIAL_EASE, FIRST_INTERVAL, 1, is_correct=True)
    assert (ease, interval_days, reps) == (INITIAL_EASE, SECOND_INTERVAL, 2)


def test_third_consecutive_correct_answer_grows_interval_by_ease():
    # ease 2.5 x interval 6 = 15 exactly - avoids a .5 rounding tie so this
    # is stable regardless of round-half-to-even collation.
    ease, interval_days, reps = next_state(INITIAL_EASE, SECOND_INTERVAL, 2, is_correct=True)
    assert (ease, interval_days, reps) == (INITIAL_EASE, 15, 3)


def test_correct_answer_leaves_ease_unchanged():
    ease, _, _ = next_state(1.7, 3, 2, is_correct=True)
    assert ease == 1.7


def test_wrong_answer_drops_ease_and_resets_interval_and_reps():
    ease, interval_days, reps = next_state(INITIAL_EASE, 15, 3, is_correct=False)
    assert ease == pytest.approx(INITIAL_EASE - EASE_DROP)
    assert interval_days == 0
    assert reps == 0


def test_repeated_wrong_answers_floor_ease_at_min_ease():
    ease, interval_days, reps = INITIAL_EASE, 0, 0
    for _ in range(20):
        ease, interval_days, reps = next_state(ease, interval_days, reps, is_correct=False)
    assert ease == MIN_EASE
    assert interval_days == 0
    assert reps == 0


# --- record_review (DB) -------------------------------------------------------

NOW = datetime(2026, 7, 9, 12, 0, tzinfo=UTC)


async def _seed_question(db_session, **overrides) -> Question:
    defaults = dict(
        catalog_number=1,
        scope="general",
        text_de="Frage?",
        options=["a", "b", "c", "d"],
        correct_index=0,
        topic=None,
        image_path=None,
        image_credit=None,
        catalog_version="2025-05-07",
    )
    defaults.update(overrides)
    question = Question(**defaults)
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    return question


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=1)
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _get_state(db_session, user_id: int, question_id: int) -> SrsState:
    result = await db_session.execute(
        select(SrsState).where(SrsState.user_id == user_id, SrsState.question_id == question_id)
    )
    return result.scalar_one()


async def test_record_review_creates_a_fresh_row_on_first_review(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)

    await record_review(db_session, user.id, question.id, is_correct=True, now=NOW)
    await db_session.commit()

    state = await _get_state(db_session, user.id, question.id)
    assert state.ease == INITIAL_EASE
    assert state.interval_days == FIRST_INTERVAL
    assert state.reps == 1
    assert state.due_at == NOW + timedelta(days=FIRST_INTERVAL)
    assert state.last_reviewed_at == NOW


async def test_record_review_correct_bumps_reps_and_pushes_due_at_out(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)
    await record_review(db_session, user.id, question.id, is_correct=True, now=NOW)
    await db_session.commit()

    later = NOW + timedelta(days=FIRST_INTERVAL)
    await record_review(db_session, user.id, question.id, is_correct=True, now=later)
    await db_session.commit()

    state = await _get_state(db_session, user.id, question.id)
    assert state.reps == 2
    assert state.interval_days == SECOND_INTERVAL
    assert state.due_at == later + timedelta(days=SECOND_INTERVAL)
    assert state.last_reviewed_at == later


async def test_record_review_wrong_floors_ease_and_is_due_immediately(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)
    when = NOW
    for _ in range(20):
        await record_review(db_session, user.id, question.id, is_correct=False, now=when)
        await db_session.commit()
        when += timedelta(days=1)

    state = await _get_state(db_session, user.id, question.id)
    assert state.ease == MIN_EASE
    assert state.interval_days == 0
    assert state.reps == 0
    # last call's `now` is what due_at/last_reviewed_at land on (interval 0).
    last_now = when - timedelta(days=1)
    assert state.due_at == last_now
    assert state.last_reviewed_at == last_now


async def test_record_review_does_not_commit(db_session):
    # record_review must participate in the caller's transaction, not own it
    # (handle_answer adds an Attempt + calls record_review, then commits
    # once). Rolling back after record_review (no commit) must undo it.
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)
    user_id, question_id = user.id, question.id  # rollback() expires user/question below

    await record_review(db_session, user_id, question_id, is_correct=True, now=NOW)
    await db_session.rollback()

    result = await db_session.execute(
        select(SrsState).where(SrsState.user_id == user_id, SrsState.question_id == question_id)
    )
    assert result.scalar_one_or_none() is None
