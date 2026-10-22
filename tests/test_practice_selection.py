"""backend.core.practice_selection.pick_next_question (issue #7): interleave
unseen questions (no srs_state row) with due reviews (srs_state.due_at <=
now, most overdue first), scoped to general + the user's Bundesland, without
starving either bucket while both are non-empty.
"""

from datetime import UTC, datetime, timedelta

import pytest

from backend.core.models import Attempt, Question, SrsState, User
from backend.core.practice_selection import (
    NEW_QUESTION_EVERY,
    capped_question_ids,
    pick_next_due_question,
    pick_next_question,
)
from backend.core.srs import INITIAL_EASE, record_review

NOW = datetime(2026, 7, 9, 12, 0, tzinfo=UTC)


async def _make_question(db_session, **overrides) -> Question:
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


async def _make_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=1)
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _make_srs_state(db_session, user: User, question: Question, due_at: datetime) -> SrsState:
    state = SrsState(
        user_id=user.id,
        question_id=question.id,
        ease=INITIAL_EASE,
        interval_days=0,
        reps=0,
        due_at=due_at,
    )
    db_session.add(state)
    await db_session.commit()
    return state


async def _make_practice_attempts(db_session, user: User, question: Question, n: int) -> None:
    """Insert `n` practice Attempt rows against `question`, only to drive the
    interleave counter in pick_next_question — content doesn't matter.
    """
    for _ in range(n):
        db_session.add(
            Attempt(
                user_id=user.id,
                question_id=question.id,
                mode="practice",
                chosen_option=0,
                is_correct=True,
            )
        )
    await db_session.commit()


# --- unseen bucket -------------------------------------------------------------


async def test_prefers_an_unseen_question_when_no_reviews_are_due(db_session):
    reviewed = await _make_question(db_session, catalog_number=1)
    unseen = await _make_question(db_session, catalog_number=2)
    user = await _make_user(db_session)
    await _make_srs_state(db_session, user, reviewed, due_at=NOW + timedelta(days=30))

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == unseen.id


async def test_unseen_questions_are_served_in_random_not_catalog_order(db_session):
    # issue #15: unseen used to be a deterministic order_by(catalog_number),
    # so every user saw the same sequence. Assert it's no longer pinned to
    # catalog order: across many picks (no state changes between them, so
    # the same pool is re-queried every time), more than one question shows
    # up. With 10 candidates, the odds of 40 random draws landing on a
    # single one by chance are astronomically small.
    questions = [await _make_question(db_session, catalog_number=n) for n in range(1, 11)]
    user = await _make_user(db_session)

    picked_ids = set()
    for _ in range(40):
        picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)
        picked_ids.add(picked.id)

    assert len(picked_ids) > 1
    assert picked_ids <= {q.id for q in questions}


async def test_a_question_with_an_attempt_but_no_srs_state_row_still_counts_as_unseen(db_session):
    # Unseen is defined by srs_state absence, not Attempt absence (that's
    # the semantic this issue changes) - an Attempt with no matching
    # srs_state row must not hide the question.
    question = await _make_question(db_session)
    user = await _make_user(db_session)
    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            mode="practice",
            chosen_option=0,
            is_correct=True,
        )
    )
    await db_session.commit()

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == question.id


# --- due-review bucket ----------------------------------------------------------


async def test_serves_a_due_review_once_nothing_is_unseen(db_session):
    question = await _make_question(db_session)
    user = await _make_user(db_session)
    await _make_srs_state(db_session, user, question, due_at=NOW - timedelta(days=1))

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == question.id


async def test_due_reviews_are_served_most_overdue_first(db_session):
    less_overdue = await _make_question(db_session, catalog_number=1)
    more_overdue = await _make_question(db_session, catalog_number=2)
    user = await _make_user(db_session)
    await _make_srs_state(db_session, user, less_overdue, due_at=NOW - timedelta(days=1))
    await _make_srs_state(db_session, user, more_overdue, due_at=NOW - timedelta(days=10))

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == more_overdue.id


async def test_a_review_not_yet_due_is_served_when_nothing_is_new_or_due(db_session):
    question = await _make_question(db_session)
    user = await _make_user(db_session)
    await _make_srs_state(db_session, user, question, due_at=NOW + timedelta(days=1))

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == question.id


# --- interleave / no starvation --------------------------------------------------


async def test_interleave_serves_both_unseen_and_due_over_a_run_of_picks(db_session):
    user = await _make_user(db_session)
    due_question = await _make_question(db_session, catalog_number=1)
    await _make_srs_state(db_session, user, due_question, due_at=NOW - timedelta(days=1))
    unseen_questions = [
        await _make_question(db_session, catalog_number=n) for n in range(2, 10)
    ]

    picked_ids = []
    last_picked = None
    for n in range(2 * NEW_QUESTION_EVERY):
        if n > 0:  # advance the interleave counter between picks, like real attempts do
            await _make_practice_attempts(db_session, user, last_picked, 1)
        picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)
        picked_ids.append(picked.id if picked else None)
        last_picked = picked

    unseen_ids = {q.id for q in unseen_questions}
    assert due_question.id in picked_ids, "due review must be served at least once"
    assert unseen_ids & set(picked_ids), "an unseen question must be served at least once"
    # first pick (n=0, 0 % NEW_QUESTION_EVERY == 0) is the unseen branch
    assert picked_ids[0] in unseen_ids


async def test_wrong_answer_resurfaces_sooner_than_a_correct_ones_next_review(db_session):
    # Acceptance criterion: a wrongly answered question comes back due
    # before a correctly answered one's (later) next review.
    user = await _make_user(db_session)
    wrong_q = await _make_question(db_session, catalog_number=1)
    correct_q = await _make_question(db_session, catalog_number=2)
    await record_review(db_session, user.id, wrong_q.id, is_correct=False, now=NOW)
    await record_review(db_session, user.id, correct_q.id, is_correct=True, now=NOW)
    await db_session.commit()

    # Time-travel to just after the wrong answer is due (immediately) but
    # before the correct answer's 1-day-out review.
    later = NOW + timedelta(hours=1)
    picked = await pick_next_question(db_session, user.id, bundesland=None, now=later)

    assert picked.id == wrong_q.id


# --- pool scoping ----------------------------------------------------------------


async def test_pool_includes_users_own_bundesland_question(db_session):
    # Only a same-state question is unseen (general already has srs_state),
    # so picking it back proves the Bundesland scope is genuinely included.
    general = await _make_question(db_session, scope="general", catalog_number=1)
    own_state = await _make_question(db_session, scope="BY", catalog_number=1)
    user = await _make_user(db_session, bundesland="BY")
    await _make_srs_state(db_session, user, general, due_at=NOW + timedelta(days=30))

    picked = await pick_next_question(db_session, user.id, bundesland="BY", now=NOW)

    assert picked.id == own_state.id


async def test_pool_excludes_other_bundeslaender(db_session):
    general = await _make_question(db_session, scope="general", catalog_number=1)
    own_state = await _make_question(db_session, scope="BY", catalog_number=1)
    other_state = await _make_question(db_session, scope="BW", catalog_number=1)
    user = await _make_user(db_session, bundesland="BY")
    # Mark the in-pool questions seen (due later) so the due-review branch
    # (which still must respect the scope filter) can't accidentally win.
    await _make_srs_state(db_session, user, general, due_at=NOW + timedelta(days=30))
    await _make_srs_state(db_session, user, own_state, due_at=NOW - timedelta(days=1))

    picked = await pick_next_question(db_session, user.id, bundesland="BY", now=NOW)

    assert picked.id == own_state.id
    assert picked.id != other_state.id


async def test_returns_none_when_pool_is_empty(db_session):
    user = await _make_user(db_session)

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked is None


# --- immediate-repeat cap (issue #27) --------------------------------------------


async def test_wrong_answer_is_not_reserved_back_to_back_across_a_session(db_session):
    # UX finding U2 / issue #27 repro: a wrongly-answered question is the
    # only due item, so it wins every non-unseen turn and gets re-served
    # back-to-back for several picks in a row - observed 5x within one
    # 8-question session in the click-through. Simulate 8 pick-then-answer
    # turns (matching how the bot/API actually drive this: record an Attempt
    # and call record_review right after each pick, before the next pick).
    # The repeatedly-wrong question must never be served twice in a row
    # while the pool still has other (unseen) questions to offer instead.
    user = await _make_user(db_session)
    wrong_q = await _make_question(db_session, catalog_number=1)
    await record_review(db_session, user.id, wrong_q.id, is_correct=False, now=NOW)
    await db_session.commit()
    for n in range(2, 9):
        await _make_question(db_session, catalog_number=n)

    picked_ids = []
    for _ in range(8):
        picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)
        assert picked is not None
        picked_ids.append(picked.id)
        db_session.add(
            Attempt(
                user_id=user.id,
                question_id=picked.id,
                mode="practice",
                chosen_option=0,
                is_correct=picked.id != wrong_q.id,
            )
        )
        await record_review(
            db_session, user.id, picked.id, is_correct=picked.id != wrong_q.id, now=NOW
        )
        await db_session.commit()

    consecutive_repeats = sum(
        1 for a, b in zip(picked_ids, picked_ids[1:]) if a == b == wrong_q.id
    )
    assert consecutive_repeats == 0, (
        f"wrong_q was re-served back-to-back in this pick sequence: {picked_ids}"
    )


async def test_serves_the_only_question_when_the_entire_pool_is_just_failed(db_session):
    # Edge case the guard above must not break: if the ENTIRE pool is a
    # single just-failed question (no unseen, no other due candidate),
    # excluding the last-served question must not starve the user - it has
    # to fall back to serving it anyway rather than returning None/looping.
    user = await _make_user(db_session)
    question = await _make_question(db_session)
    await record_review(db_session, user.id, question.id, is_correct=False, now=NOW)
    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            mode="practice",
            chosen_option=1,
            is_correct=False,
        )
    )
    await db_session.commit()

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked is not None
    assert picked.id == question.id


# --- practise any question any time ---------------------------------------------


async def _make_not_due(db_session, user, number, reps, last_reviewed_at=NOW) -> Question:
    question = await _make_question(db_session, catalog_number=number)
    db_session.add(
        SrsState(
            user_id=user.id,
            question_id=question.id,
            reps=reps,
            due_at=NOW + timedelta(days=1),
            last_reviewed_at=last_reviewed_at,
        )
    )
    await db_session.commit()
    return question


async def test_not_due_questions_are_served_lowest_streak_first(db_session):
    user = await _make_user(db_session)
    learned = await _make_not_due(db_session, user, 1, reps=3)
    two = await _make_not_due(db_session, user, 2, reps=2)
    one = await _make_not_due(db_session, user, 3, reps=1)
    red = await _make_not_due(db_session, user, 4, reps=0)

    served = []
    for question in (red, one, two, learned):
        picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)
        served.append(picked.id)
        # Take the served question out of the not-due set for the next pick.
        await db_session.delete(await db_session.get(Question, question.id))
        await db_session.commit()

    assert served == [red.id, one.id, two.id, learned.id]


async def test_learned_questions_are_served_oldest_review_first(db_session):
    user = await _make_user(db_session)
    await _make_not_due(db_session, user, 1, reps=3, last_reviewed_at=NOW - timedelta(days=1))
    oldest = await _make_not_due(
        db_session, user, 2, reps=5, last_reviewed_at=NOW - timedelta(days=9)
    )
    await _make_not_due(db_session, user, 3, reps=4, last_reviewed_at=NOW - timedelta(days=4))

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == oldest.id


async def test_not_due_pick_skips_the_question_just_answered(db_session):
    user = await _make_user(db_session)
    red = await _make_not_due(db_session, user, 1, reps=0)
    learned = await _make_not_due(db_session, user, 2, reps=3)
    await _make_practice_attempts(db_session, user, red, 1)

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == learned.id


async def test_one_question_pool_serves_the_question_just_answered_correctly(db_session):
    user = await _make_user(db_session)
    question = await _make_question(db_session)
    await record_review(db_session, user.id, question.id, is_correct=True, now=NOW)
    await _make_practice_attempts(db_session, user, question, 1)

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == question.id


# --- daily limit: 3 practice answers per question per Berlin day --------------


async def _answer_at(db_session, user, question, answered_at, n=1, mode="practice") -> None:
    for _ in range(n):
        db_session.add(
            Attempt(
                user_id=user.id,
                question_id=question.id,
                mode=mode,
                chosen_option=0,
                is_correct=True,
                answered_at=answered_at,
            )
        )
    await db_session.commit()


@pytest.mark.parametrize("bucket", ["unseen", "due", "not_due"])
async def test_mixed_does_not_serve_a_question_with_3_practice_answers_today(db_session, bucket):
    user = await _make_user(db_session)
    capped = await _make_question(db_session, catalog_number=1)
    other = await _make_question(db_session, catalog_number=2)
    if bucket == "due":
        await _make_srs_state(db_session, user, capped, due_at=NOW - timedelta(hours=1))
    elif bucket == "not_due":
        db_session.add(
            SrsState(user_id=user.id, question_id=capped.id, reps=0, due_at=NOW + timedelta(days=1))
        )
        await db_session.commit()
    # `other` is Learned and not due, so every bucket prefers `capped` without the limit.
    db_session.add(
        SrsState(user_id=user.id, question_id=other.id, reps=3, due_at=NOW + timedelta(days=3))
    )
    await db_session.commit()
    await _answer_at(db_session, user, capped, NOW - timedelta(hours=2), n=3)
    await _answer_at(db_session, user, other, NOW - timedelta(hours=1))  # the last answer

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == other.id


async def test_mixed_serves_a_question_with_2_practice_answers_today(db_session):
    user = await _make_user(db_session)
    question = await _make_question(db_session)
    await _answer_at(db_session, user, question, NOW - timedelta(hours=1), n=2)

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == question.id


async def test_mixed_returns_none_when_every_pool_question_is_capped_today(db_session):
    user = await _make_user(db_session)
    for number in (1, 2):
        question = await _make_question(db_session, catalog_number=number)
        await record_review(db_session, user.id, question.id, is_correct=True, now=NOW)
        await _answer_at(db_session, user, question, NOW - timedelta(hours=1), n=3)

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked is None


@pytest.mark.parametrize(
    ("answered_at", "now", "served"),
    [
        # 23:30 Berlin (CEST), then 00:10 Berlin the next day: same UTC date, new Berlin day.
        (
            datetime(2026, 7, 8, 21, 30, tzinfo=UTC),
            datetime(2026, 7, 8, 22, 10, tzinfo=UTC),
            True,
        ),
        # 00:10 Berlin, then 23:50 Berlin the same day: different UTC dates, one Berlin day.
        (
            datetime(2026, 7, 8, 22, 10, tzinfo=UTC),
            datetime(2026, 7, 9, 21, 50, tzinfo=UTC),
            False,
        ),
        # 25 October 2026 has 25 hours (CEST to CET): 00:30 and 23:30 Berlin are one day.
        (
            datetime(2026, 10, 24, 22, 30, tzinfo=UTC),
            datetime(2026, 10, 25, 22, 30, tzinfo=UTC),
            False,
        ),
        # 23:30 Berlin on 25 October (CET), then 00:10 Berlin on 26 October.
        (
            datetime(2026, 10, 25, 22, 30, tzinfo=UTC),
            datetime(2026, 10, 25, 23, 10, tzinfo=UTC),
            True,
        ),
        # 29 March 2026 has 23 hours (CET to CEST): 00:30 and 23:30 Berlin are one day.
        (
            datetime(2026, 3, 28, 23, 30, tzinfo=UTC),
            datetime(2026, 3, 29, 21, 30, tzinfo=UTC),
            False,
        ),
    ],
)
async def test_the_daily_limit_resets_at_berlin_midnight(db_session, answered_at, now, served):
    user = await _make_user(db_session)
    question = await _make_question(db_session)
    await _answer_at(db_session, user, question, answered_at, n=3)

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=now)

    assert (picked is not None) is served


async def test_exam_answers_do_not_count_toward_the_daily_limit(db_session):
    user = await _make_user(db_session)
    question = await _make_question(db_session)
    await _answer_at(db_session, user, question, NOW - timedelta(hours=1), n=2)
    await _answer_at(db_session, user, question, NOW - timedelta(hours=1), n=3, mode="exam")

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == question.id


async def test_due_practice_skips_a_due_question_with_3_practice_answers_today(db_session):
    user = await _make_user(db_session)
    capped = await _make_question(db_session, catalog_number=1)
    other = await _make_question(db_session, catalog_number=2)
    await _make_srs_state(db_session, user, capped, due_at=NOW - timedelta(days=2))
    await _make_srs_state(db_session, user, other, due_at=NOW - timedelta(hours=1))
    await _answer_at(db_session, user, capped, NOW - timedelta(hours=2), n=3)

    picked = await pick_next_due_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked.id == other.id


async def test_due_practice_returns_none_when_every_due_question_is_capped(db_session):
    user = await _make_user(db_session)
    question = await _make_question(db_session)
    await _make_srs_state(db_session, user, question, due_at=NOW - timedelta(hours=1))
    await _answer_at(db_session, user, question, NOW - timedelta(hours=2), n=3)

    picked = await pick_next_due_question(db_session, user.id, bundesland=None, now=NOW)

    assert picked is None


async def test_answers_on_a_later_berlin_day_do_not_cap_today(db_session):
    user = await _make_user(db_session)
    question = await _make_question(db_session)
    # 23:50 Berlin; the answers are at 00:10 Berlin the next day.
    now = datetime(2026, 7, 9, 21, 50, tzinfo=UTC)
    await _answer_at(db_session, user, question, datetime(2026, 7, 9, 22, 10, tzinfo=UTC), n=3)

    picked = await pick_next_question(db_session, user.id, bundesland=None, now=now)

    assert picked.id == question.id


async def test_capped_question_ids_rejects_a_naive_now(db_session):
    user = await _make_user(db_session)

    with pytest.raises(ValueError, match="timezone-aware"):
        await capped_question_ids(db_session, user.id, datetime(2026, 7, 9, 12, 0))
