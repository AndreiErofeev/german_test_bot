"""backend.core.srs: the pure step rule (``next_state``) and the
``record_review`` DB upsert. A correct practice answer adds at most one
streak step per Europe/Berlin calendar day.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from backend.core.models import Question, SrsState, User
from backend.core.question_status import question_status
from backend.core.srs import (
    EASE_DROP,
    INITIAL_EASE,
    MIN_EASE,
    SrsValues,
    next_state,
    record_review,
)

# --- next_state (pure, no DB, no clock) ---------------------------------------

# 2026-07-09 is in summer time: Berlin = UTC+2.
DAY0_10 = datetime(2026, 7, 9, 8, 0, tzinfo=UTC)  # 10:00 Berlin, day 0
DAY1_START = datetime(2026, 7, 9, 22, 0, tzinfo=UTC)  # 00:00 Berlin, day 1


def _answers(*steps: tuple[datetime, bool]) -> SrsValues:
    state = None
    for when, is_correct in steps:
        state = next_state(state, is_correct, when)
    return state


def test_first_correct_answer_is_step_one_due_at_start_of_next_berlin_day():
    state = next_state(None, True, DAY0_10)
    assert state.reps == 1
    assert state.ease == INITIAL_EASE
    assert state.due_at == DAY1_START
    assert state.last_reviewed_at == DAY0_10


def test_second_correct_answer_on_same_berlin_day_changes_nothing():
    first = next_state(None, True, DAY0_10)
    assert next_state(first, True, DAY0_10 + timedelta(hours=3)) == first


def test_answer_at_23_00_then_08_00_next_day_counts_as_two_steps():
    late = datetime(2026, 7, 9, 21, 0, tzinfo=UTC)  # 23:00 Berlin, day 0
    early = datetime(2026, 7, 10, 6, 0, tzinfo=UTC)  # 08:00 Berlin, day 1
    state = _answers((late, True), (early, True))
    assert state.reps == 2
    assert state.due_at == datetime(2026, 7, 10, 22, 0, tzinfo=UTC)  # 00:00 Berlin, day 2


def test_23_30_utc_and_00_30_utc_are_the_same_berlin_day():
    # 01:30 and 02:30 Berlin on 2026-07-10: two different UTC dates, one Berlin day.
    state = _answers(
        (datetime(2026, 7, 9, 23, 30, tzinfo=UTC), True),
        (datetime(2026, 7, 10, 0, 30, tzinfo=UTC), True),
    )
    assert state.reps == 1


def test_next_day_start_follows_daylight_saving_change():
    # 2026-10-24 is the last summer-time day; 2026-10-25 00:00 Berlin = 22:00 UTC.
    state = next_state(None, True, datetime(2026, 10, 24, 10, 0, tzinfo=UTC))
    assert state.due_at == datetime(2026, 10, 24, 22, 0, tzinfo=UTC)
    # In winter time the next day starts at 23:00 UTC.
    state = next_state(None, True, datetime(2026, 10, 25, 10, 0, tzinfo=UTC))
    assert state.due_at == datetime(2026, 10, 25, 23, 0, tzinfo=UTC)


def test_answers_on_day_0_1_2_make_the_question_learned_due_in_3_days():
    day2 = DAY0_10 + timedelta(days=2)
    state = _answers((DAY0_10, True), (DAY0_10 + timedelta(days=1), True), (day2, True))
    assert state.reps == 3
    assert state.interval_days == 3
    assert state.due_at == day2 + timedelta(days=3)
    assert question_status(state.reps) == "learned"


def test_steps_after_learned_grow_the_interval_by_ease():
    day2 = DAY0_10 + timedelta(days=2)
    day5 = day2 + timedelta(days=3)
    state = _answers(
        (DAY0_10, True), (DAY0_10 + timedelta(days=1), True), (day2, True), (day5, True)
    )
    assert state.reps == 4
    assert state.interval_days == 8  # round(3 x 2.5) = round(7.5) = 8
    assert state.due_at == day5 + timedelta(days=8)


def test_wrong_answer_resets_streak_drops_ease_and_is_due_now():
    day2 = DAY0_10 + timedelta(days=2)
    state = _answers((DAY0_10, True), (DAY0_10 + timedelta(days=1), True), (day2, True))
    wrong_at = day2 + timedelta(hours=1)  # same day as the last step
    state = next_state(state, False, wrong_at)
    assert state.reps == 0
    assert state.interval_days == 0
    assert state.ease == pytest.approx(INITIAL_EASE - EASE_DROP)
    assert state.due_at == wrong_at


def test_wrong_then_correct_on_same_day_is_streak_one():
    state = _answers((DAY0_10, False), (DAY0_10 + timedelta(hours=1), True))
    assert state.reps == 1
    assert state.due_at == DAY1_START


def test_step_then_wrong_then_correct_on_same_day_is_streak_one():
    state = _answers(
        (DAY0_10 - timedelta(hours=1), True),
        (DAY0_10, False),
        (DAY0_10 + timedelta(hours=1), True),
    )
    assert state.reps == 1


def test_repeated_wrong_answers_floor_ease_at_min_ease():
    state = None
    for hour in range(20):
        state = next_state(state, False, DAY0_10 + timedelta(hours=hour))
    assert state.ease == MIN_EASE
    assert state.reps == 0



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
    assert state.reps == 1
    assert state.due_at == datetime(2026, 7, 9, 22, 0, tzinfo=UTC)  # 00:00 Berlin, next day
    assert state.last_reviewed_at == NOW


async def test_record_review_on_day_0_1_2_makes_the_question_learned(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)
    for day in range(3):
        await record_review(
            db_session, user.id, question.id, is_correct=True, now=NOW + timedelta(days=day)
        )
        await db_session.commit()

    state = await _get_state(db_session, user.id, question.id)
    assert state.reps == 3
    assert state.due_at == NOW + timedelta(days=5)
    assert question_status(state.reps) == "learned"


async def test_record_review_second_correct_on_same_day_changes_no_field(db_session):
    user = await _seed_user(db_session)
    question = await _seed_question(db_session)
    await record_review(db_session, user.id, question.id, is_correct=True, now=NOW)
    await db_session.commit()

    later = NOW + timedelta(hours=2)
    await record_review(db_session, user.id, question.id, is_correct=True, now=later)
    await db_session.commit()

    state = await _get_state(db_session, user.id, question.id)
    assert state.reps == 1
    assert state.due_at == datetime(2026, 7, 9, 22, 0, tzinfo=UTC)
    assert state.last_reviewed_at == NOW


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
