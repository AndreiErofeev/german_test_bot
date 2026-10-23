"""backend.core.dashboard.build_dashboard: pool composition, coverage,
recent accuracy, streak, per-topic mastery (degrading to one overall entry
while Question.topic is unset), and weakest questions (issue #10, design
§4/§6). Seeds its own question pool per test, like tests/test_exam.py.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from backend.core.dashboard import (
    MAX_WEAKEST,
    compute_streak,
)
from backend.core.dashboard import (
    build_dashboard as _build_dashboard,
)
from backend.core.models import Attempt, Question, SrsState, User

NOW = datetime(2026, 7, 11, 12, 0, tzinfo=UTC)


async def _seed_questions(db_session, scope: str, count: int, start: int = 1, **overrides):
    questions = []
    for i in range(start, start + count):
        defaults = dict(
            catalog_number=i,
            scope=scope,
            text_de=f"Frage {scope} {i}?",
            options=["A", "B", "C", "D"],
            correct_index=0,
            topic=None,
            image_path=None,
            image_credit=None,
            catalog_version="test",
        )
        defaults.update(overrides)
        q = Question(**defaults)
        db_session.add(q)
        questions.append(q)
    await db_session.commit()
    for q in questions:
        await db_session.refresh(q)
    return questions


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=42, ui_lang="de", translation_lang="none", bundesland=None)
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _seed_attempt(db_session, user: User, question: Question, is_correct: bool, when):
    attempt = Attempt(
        user_id=user.id,
        question_id=question.id,
        mode="practice",
        chosen_option=0 if is_correct else 1,
        is_correct=is_correct,
        answered_at=when,
    )
    db_session.add(attempt)
    await db_session.commit()


async def _seed_srs(db_session, user: User, question: Question, due_at):
    state = SrsState(user_id=user.id, question_id=question.id, due_at=due_at)
    db_session.add(state)
    await db_session.commit()


# --- pool composition ------------------------------------------------------------


async def test_pool_size_is_general_only_when_bundesland_unset(db_session):
    await _seed_questions(db_session, "general", 20)
    await _seed_questions(db_session, "BY", 10)  # not in pool: bundesland unset
    user = await _seed_user(db_session, bundesland=None)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.pool_size == 20


async def test_pool_size_includes_bundesland_questions_when_set(db_session):
    await _seed_questions(db_session, "general", 20)
    await _seed_questions(db_session, "BY", 10)
    await _seed_questions(db_session, "BE", 10)  # a different state: not in pool
    user = await _seed_user(db_session, bundesland="BY")

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.pool_size == 30


# --- coverage / due_count ----------------------------------------------------------


async def test_no_activity_zero_coverage_and_due_count(db_session):
    await _seed_questions(db_session, "general", 10)
    user = await _seed_user(db_session)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.due_count == 0
    assert dashboard.readiness < 0.05  # coverage=0, accuracy=0 -> blind-guess baseline


async def test_due_count_only_counts_pool_questions_due_now(db_session):
    general = await _seed_questions(db_session, "general", 3)
    other_state = await _seed_questions(db_session, "BE", 1, start=1)  # not in pool
    user = await _seed_user(db_session, bundesland=None)

    await _seed_srs(db_session, user, general[0], due_at=NOW - timedelta(days=1))  # due
    await _seed_srs(db_session, user, general[1], due_at=NOW + timedelta(days=5))  # not due yet
    await _seed_srs(db_session, user, other_state[0], due_at=NOW - timedelta(days=1))  # not pool

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.due_count == 1


async def test_due_count_leaves_out_due_questions_with_3_practice_answers_today(db_session):
    capped, open_ = await _seed_questions(db_session, "general", 2)
    user = await _seed_user(db_session, bundesland=None)
    for question in (capped, open_):
        await _seed_srs(db_session, user, question, due_at=NOW - timedelta(hours=1))
    for _ in range(3):
        await _seed_attempt(db_session, user, capped, False, when=NOW - timedelta(hours=2))

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.due_count == 1


async def test_full_coverage_and_high_accuracy_gives_high_readiness(db_session):
    general = await _seed_questions(db_session, "general", 5)
    user = await _seed_user(db_session)

    for q in general:
        await _seed_srs(db_session, user, q, due_at=NOW + timedelta(days=10))
        await _seed_attempt(db_session, user, q, is_correct=True, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.readiness > 0.99


# --- has_attempts signal (issue #20, cold-start dashboard empty state) --------------


async def test_has_attempts_false_for_a_brand_new_user(db_session):
    await _seed_questions(db_session, "general", 5)
    user = await _seed_user(db_session)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.has_attempts is False


async def test_has_attempts_true_after_a_single_attempt(db_session):
    general = await _seed_questions(db_session, "general", 5)
    user = await _seed_user(db_session)

    await _seed_attempt(db_session, user, general[0], is_correct=True, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.has_attempts is True


# --- explored_count (Home progress bar) ---------------------------------------------


async def test_explored_count_counts_distinct_pool_questions_with_any_attempt(db_session):
    general = await _seed_questions(db_session, "general", 5)
    other_land = await _seed_questions(db_session, "BY", 2, start=301)
    user = await _seed_user(db_session)

    await _seed_attempt(db_session, user, general[0], is_correct=True, when=NOW)
    await _seed_attempt(db_session, user, general[0], is_correct=False, when=NOW)
    await _seed_attempt(db_session, user, general[1], is_correct=False, when=NOW)
    await _seed_attempt(db_session, user, other_land[0], is_correct=True, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.explored_count == 2


async def test_explored_count_ignores_exam_answers(db_session):
    general = await _seed_questions(db_session, "general", 3)
    user = await _seed_user(db_session)
    await _seed_attempt(db_session, user, general[0], is_correct=True, when=NOW)
    db_session.add(
        Attempt(
            user_id=user.id, question_id=general[1].id, mode="exam",
            chosen_option=0, is_correct=True, answered_at=NOW,
        )
    )
    await db_session.commit()

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.explored_count == 1


async def test_explored_count_is_zero_for_a_new_user(db_session):
    await _seed_questions(db_session, "general", 5)
    user = await _seed_user(db_session)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.explored_count == 0


# --- recent accuracy window ---------------------------------------------------------


async def test_recent_accuracy_uses_only_last_50_attempts(db_session):
    general = await _seed_questions(db_session, "general", 1)
    q = general[0]
    user = await _seed_user(db_session)

    # 60 wrong attempts, oldest first, then 50 correct ones (most recent 50).
    base = NOW - timedelta(days=200)
    for i in range(60):
        await _seed_attempt(db_session, user, q, is_correct=False, when=base + timedelta(hours=i))
    for i in range(50):
        await _seed_attempt(
            db_session, user, q, is_correct=True, when=NOW - timedelta(hours=50 - i)
        )

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.recent_accuracy == 1.0


async def test_coverage_is_srs_state_rows_over_pool_size(db_session):
    general = await _seed_questions(db_session, "general", 4)
    user = await _seed_user(db_session)

    await _seed_srs(db_session, user, general[0], due_at=NOW + timedelta(days=10))
    await _seed_srs(db_session, user, general[1], due_at=NOW + timedelta(days=10))

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.coverage == 0.5


# --- streak (pure function) ---------------------------------------------------------


def test_streak_zero_with_no_attempt_dates():
    assert compute_streak(set(), today=date(2026, 7, 11)) == 0


def test_streak_counts_back_from_today():
    today = date(2026, 7, 11)
    dates = {today, today - timedelta(days=1), today - timedelta(days=2)}
    assert compute_streak(dates, today) == 3


def test_streak_counts_back_from_yesterday_when_nothing_today_yet():
    today = date(2026, 7, 11)
    dates = {today - timedelta(days=1), today - timedelta(days=2)}
    assert compute_streak(dates, today) == 2


def test_streak_is_zero_when_gap_before_yesterday():
    today = date(2026, 7, 11)
    dates = {today - timedelta(days=3)}
    assert compute_streak(dates, today) == 0


def test_streak_stops_at_a_gap():
    today = date(2026, 7, 11)
    dates = {today, today - timedelta(days=1), today - timedelta(days=3)}  # gap at day 2
    assert compute_streak(dates, today) == 2


async def test_streak_end_to_end_through_build_dashboard(db_session):
    general = await _seed_questions(db_session, "general", 1)
    q = general[0]
    user = await _seed_user(db_session)

    await _seed_attempt(db_session, user, q, is_correct=True, when=NOW)
    await _seed_attempt(db_session, user, q, is_correct=True, when=NOW - timedelta(days=1))
    await _seed_attempt(db_session, user, q, is_correct=True, when=NOW - timedelta(days=2))

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.streak_days == 3


async def test_streak_counts_berlin_days_not_utc_days(db_session):
    general = await _seed_questions(db_session, "general", 1)
    user = await _seed_user(db_session)
    # 2026-07-10 22:30 UTC = 00:30 Berlin (07-11); 2026-07-11 10:00 UTC = 12:00 Berlin (07-11).
    await _seed_attempt(
        db_session, user, general[0], is_correct=True,
        when=datetime(2026, 7, 10, 22, 30, tzinfo=UTC),
    )
    await _seed_attempt(
        db_session, user, general[0], is_correct=True,
        when=datetime(2026, 7, 11, 10, 0, tzinfo=UTC),
    )

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.streak_days == 1


# --- per-topic mastery (degrade gracefully when Question.topic is unset) ------------


async def test_mastery_is_one_overall_entry_when_no_topics(db_session):
    general = await _seed_questions(db_session, "general", 4)  # all topic=None
    user = await _seed_user(db_session)

    await _seed_attempt(db_session, user, general[0], is_correct=True, when=NOW)
    await _seed_attempt(db_session, user, general[1], is_correct=False, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert len(dashboard.mastery) == 1
    entry = dashboard.mastery[0]
    assert entry.topic is None
    assert entry.total == 4
    assert entry.attempted == 2
    assert entry.mastery == 0.5


async def test_mastery_groups_by_topic_when_present(db_session):
    grundrechte = await _seed_questions(db_session, "general", 2, start=1, topic="Grundrechte")
    geschichte = await _seed_questions(db_session, "general", 2, start=3, topic="Geschichte")
    user = await _seed_user(db_session)

    await _seed_attempt(db_session, user, grundrechte[0], is_correct=True, when=NOW)
    await _seed_attempt(db_session, user, grundrechte[1], is_correct=True, when=NOW)
    await _seed_attempt(db_session, user, geschichte[0], is_correct=False, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    by_topic = {entry.topic: entry for entry in dashboard.mastery}
    assert set(by_topic) == {"Grundrechte", "Geschichte"}
    assert by_topic["Grundrechte"].mastery == 1.0
    assert by_topic["Grundrechte"].total == 2
    assert by_topic["Geschichte"].mastery == 0.0
    assert by_topic["Geschichte"].attempted == 1


async def test_mastery_attempted_counts_distinct_questions_not_attempts(db_session):
    general = await _seed_questions(db_session, "general", 3)
    user = await _seed_user(db_session)

    # SRS re-reviews the same question, so attempts routinely outnumber the
    # pool; the {attempted}/{total} label must count the question once while
    # accuracy still uses every attempt (1 correct of 2 = 0.5).
    await _seed_attempt(db_session, user, general[0], is_correct=True, when=NOW)
    await _seed_attempt(
        db_session, user, general[0], is_correct=False, when=NOW - timedelta(days=1)
    )

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    entry = dashboard.mastery[0]
    assert entry.attempted == 1
    assert entry.total == 3
    assert entry.mastery == 0.5


async def test_mastery_entry_with_no_attempts_is_zero_not_error(db_session):
    await _seed_questions(db_session, "general", 3)
    user = await _seed_user(db_session)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.mastery[0].mastery == 0.0
    assert dashboard.mastery[0].attempted == 0


# --- weakest questions ---------------------------------------------------------------


async def test_weakest_questions_exclude_questions_never_answered_wrong(db_session):
    general = await _seed_questions(db_session, "general", 2)
    user = await _seed_user(db_session)

    # QA 2026-10-02 #2: always-correct questions are not "weak".
    for q in general:
        await _seed_attempt(db_session, user, q, is_correct=True, when=NOW)
        await _seed_attempt(db_session, user, q, is_correct=True, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert dashboard.weakest_questions == []


async def test_weakest_questions_include_a_single_miss(db_session):
    general = await _seed_questions(db_session, "general", 2)
    user = await _seed_user(db_session)

    await _seed_attempt(db_session, user, general[0], is_correct=True, when=NOW)
    await _seed_attempt(db_session, user, general[1], is_correct=False, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert [w.catalog_number for w in dashboard.weakest_questions] == [2]


async def test_weakest_questions_ordered_by_accuracy_then_lapses(db_session):
    general = await _seed_questions(db_session, "general", 3)
    user = await _seed_user(db_session)

    # q0: 1/4 correct (worst accuracy)
    for correct in (True, False, False, False):
        await _seed_attempt(db_session, user, general[0], is_correct=correct, when=NOW)
    # q1: 1/2 correct, 1 lapse
    for correct in (True, False):
        await _seed_attempt(db_session, user, general[1], is_correct=correct, when=NOW)
    # q2: 2/4 correct, 2 lapses (same accuracy as q1, more lapses -> ranks worse)
    for correct in (True, True, False, False):
        await _seed_attempt(db_session, user, general[2], is_correct=correct, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    numbers = [w.catalog_number for w in dashboard.weakest_questions]
    assert numbers == [1, 3, 2]  # q0 (worst acc), q2 (same acc as q1, more lapses), q1


async def test_weakest_questions_capped_at_max(db_session):
    general = await _seed_questions(db_session, "general", MAX_WEAKEST + 3)
    user = await _seed_user(db_session)

    for q in general:
        await _seed_attempt(db_session, user, q, is_correct=False, when=NOW)
        await _seed_attempt(db_session, user, q, is_correct=False, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    assert len(dashboard.weakest_questions) == MAX_WEAKEST


async def test_weakest_question_payload_shape_and_truncation(db_session):
    long_text = "Was ist die Bedeutung von Artikel 1 des Grundgesetzes " + "x" * 60 + "?"
    general = await _seed_questions(db_session, "general", 1, text_de=long_text)
    user = await _seed_user(db_session)

    await _seed_attempt(db_session, user, general[0], is_correct=False, when=NOW)
    await _seed_attempt(db_session, user, general[0], is_correct=False, when=NOW)

    dashboard = await _build_dashboard(db_session, user, now=NOW)

    weak = dashboard.weakest_questions[0]
    assert weak.catalog_number == 1
    assert weak.scope == "general"
    assert len(weak.text_de) <= 80
    assert weak.text_de.endswith("…")
