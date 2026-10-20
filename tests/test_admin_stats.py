"""backend.core.admin_stats.build_admin_stats: the owner's usage numbers."""

from datetime import UTC, datetime, timedelta

from backend.core.admin_stats import build_admin_stats
from backend.core.models import Attempt, ExamSession, Feedback, Question, User

# 2026-07-15 21:30 UTC = 23:30 Berlin (CEST). Berlin day = 15 July.
NOW = datetime(2026, 7, 15, 21, 30, tzinfo=UTC)
BERLIN_MIDNIGHT = datetime(2026, 7, 14, 22, 0, tzinfo=UTC)


async def _question(db_session) -> Question:
    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Frage?",
        options=["a", "b", "c", "d"],
        correct_index=0,
        catalog_version="2025-05-07",
    )
    db_session.add(question)
    await db_session.commit()
    return question


async def _user(db_session, tg_id, *, created=NOW, full=True, ui="de", reminder=None) -> User:
    user = User(
        tg_user_id=tg_id,
        ui_lang=ui,
        translation_lang="none" if full else None,
        bundesland="BE" if full else None,
        reminder_time=reminder,
        created_at=created,
    )
    db_session.add(user)
    await db_session.commit()
    return user


async def _attempt(db_session, user, question, at, mode="practice") -> None:
    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            mode=mode,
            chosen_option=0,
            is_correct=True,
            answered_at=at,
        )
    )
    await db_session.commit()


async def _exam(db_session, user, finished_at, passed) -> None:
    db_session.add(
        ExamSession(
            user_id=user.id,
            bundesland="BE",
            question_ids=[],
            score=20 if passed else 5,
            passed=passed,
            started_at=NOW - timedelta(days=100),
            finished_at=finished_at,
        )
    )
    await db_session.commit()


async def test_empty_database_gives_zeros(db_session):
    stats = await build_admin_stats(db_session, now=NOW)

    assert stats.users_total == 0
    assert stats.pass_rate is None
    assert stats.users_by_ui_lang == {}


async def test_user_counts_and_windows(db_session):
    await _user(db_session, 900000001, created=NOW - timedelta(days=1))
    await _user(db_session, 900000002, created=NOW - timedelta(days=20), full=False)
    await _user(db_session, 900000003, created=NOW - timedelta(days=40), ui="ru")
    await _user(db_session, 900000004, created=NOW - timedelta(days=40), ui=None, full=False)

    stats = await build_admin_stats(db_session, now=NOW)

    assert stats.users_total == 4
    assert stats.users_onboarded == 2
    assert stats.users_new_7d == 1
    assert stats.users_new_30d == 2
    assert stats.users_by_ui_lang == {"de": 2, "ru": 1, "none": 1}


async def test_berlin_day_edge_for_today(db_session):
    question = await _question(db_session)
    late = await _user(db_session, 900000001)
    early = await _user(db_session, 900000002)
    # 21:59 UTC the day before Berlin midnight (22:00 UTC) is yesterday in Berlin.
    await _attempt(db_session, early, question, BERLIN_MIDNIGHT - timedelta(minutes=1))
    # 22:00 UTC is the first minute of the Berlin day.
    await _attempt(db_session, late, question, BERLIN_MIDNIGHT)
    await _attempt(db_session, late, question, BERLIN_MIDNIGHT + timedelta(hours=1))

    stats = await build_admin_stats(db_session, now=NOW)

    assert stats.active_today == 1
    assert stats.practice_today == 2
    assert stats.active_7d == 2
    assert stats.practice_7d == 3


async def test_day_edge_after_utc_midnight(db_session):
    """23:30 UTC on 15 July is 01:30 Berlin on 16 July: a new Berlin day."""
    question = await _question(db_session)
    user = await _user(db_session, 900000001)
    now = datetime(2026, 7, 16, 0, 10, tzinfo=UTC)  # 02:10 Berlin on the 16th
    await _attempt(db_session, user, question, datetime(2026, 7, 15, 23, 30, tzinfo=UTC))
    await _attempt(db_session, user, question, datetime(2026, 7, 15, 21, 0, tzinfo=UTC))

    stats = await build_admin_stats(db_session, now=now)

    assert stats.practice_today == 1


async def test_windows_30d_and_exam_attempts_count_as_activity_not_practice(db_session):
    question = await _question(db_session)
    user = await _user(db_session, 900000001)
    other = await _user(db_session, 900000002)
    await _attempt(db_session, user, question, NOW - timedelta(days=10))
    await _attempt(db_session, other, question, NOW - timedelta(hours=2), mode="exam")
    await _attempt(db_session, other, question, NOW - timedelta(days=31))

    stats = await build_admin_stats(db_session, now=NOW)

    assert stats.active_today == 1
    assert stats.active_7d == 1
    assert stats.active_30d == 2
    assert stats.practice_today == 0
    assert stats.practice_7d == 0


async def test_exams_pass_rate_reminders_and_feedback(db_session):
    from datetime import time

    user = await _user(db_session, 900000001, reminder=time(9, 0))
    await _user(db_session, 900000002)
    await _exam(db_session, user, NOW - timedelta(days=1), True)
    await _exam(db_session, user, NOW - timedelta(days=2), False)
    await _exam(db_session, user, NOW - timedelta(days=30), True)
    await _exam(db_session, user, NOW - timedelta(days=31), True)
    db_session.add(ExamSession(user_id=user.id, bundesland="BE", question_ids=[]))
    db_session.add(Feedback(user_id=user.id, text="a"))
    db_session.add(Feedback(user_id=user.id, text="b", status="answered"))
    await db_session.commit()

    stats = await build_admin_stats(db_session, now=NOW)

    assert stats.exams_7d == 2
    assert stats.exams_total == 4
    assert stats.pass_rate == 0.75
    assert stats.reminders_on == 1
    assert stats.feedback_new == 1
