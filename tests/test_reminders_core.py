"""backend.core.reminders (issue #13, design §6): the reminder opt-in field
helpers, eligibility query, and message rendering - all pure DB logic, no
bot/Telegram involved (that lives in backend.bot.scheduler, tested
separately with fakes).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from backend.core.dashboard import build_dashboard
from backend.core.i18n import t
from backend.core.models import Attempt, Question, SrsState, User
from backend.core.reminders import (
    BERLIN_TZ,
    REMINDER_HOUR_CHOICES,
    berlin_now,
    due_for_reminder,
    mark_reminder_offered,
    mark_reminder_sent,
    render_reminder_message,
    set_reminder_time,
    should_offer_reminder,
)

BERLIN_SUMMER_NOON = datetime(2026, 7, 12, 12, 0, tzinfo=ZoneInfo("Europe/Berlin"))


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=42, ui_lang="en", translation_lang="none", bundesland="BY")
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


def test_berlin_now_converts_a_summer_utc_instant_to_cest():
    # 2026-07-12 is deep in DST (CEST, UTC+2) - a fixed regression check that
    # the conversion is real (zoneinfo), not just a UTC passthrough.
    utc_instant = datetime(2026, 7, 12, 10, 30, tzinfo=UTC)

    result = berlin_now(utc_instant)

    assert result.tzinfo is not None
    assert result.utcoffset() == timedelta(hours=2)
    assert (result.hour, result.minute) == (12, 30)


def test_berlin_now_defaults_to_current_real_time():
    result = berlin_now()
    assert result.tzinfo == BERLIN_TZ


def test_reminder_hour_choices_are_fixed_and_on_the_hour():
    # Controller resolution #4: a small fixed set, no free-text parsing.
    assert REMINDER_HOUR_CHOICES == sorted(REMINDER_HOUR_CHOICES)
    assert all(0 <= hour <= 23 for hour in REMINDER_HOUR_CHOICES)


async def test_set_reminder_time_persists_and_clears(db_session):
    user = await _seed_user(db_session)

    await set_reminder_time(db_session, user, time(8, 0))
    await db_session.refresh(user)
    assert user.reminder_time == time(8, 0)

    await set_reminder_time(db_session, user, None)
    await db_session.refresh(user)
    assert user.reminder_time is None


async def test_reminder_set_to_a_passed_time_first_fires_tomorrow(db_session):
    """QA 2026-10-02 #7: 21:00 picked at 22:03 must not fire at once."""
    user = await _seed_user(db_session)
    now = datetime(2026, 7, 12, 22, 3, tzinfo=BERLIN_TZ)

    await set_reminder_time(db_session, user, time(21, 0), now=now)

    assert await due_for_reminder(db_session, now) == []
    tomorrow = datetime(2026, 7, 13, 21, 0, tzinfo=BERLIN_TZ)
    assert [u.id for u in await due_for_reminder(db_session, tomorrow)] == [user.id]


async def test_reminder_set_to_a_later_time_still_fires_today(db_session):
    user = await _seed_user(db_session)
    now = datetime(2026, 7, 12, 20, 0, tzinfo=BERLIN_TZ)

    await set_reminder_time(db_session, user, time(21, 0), now=now)

    later = datetime(2026, 7, 12, 21, 0, tzinfo=BERLIN_TZ)
    assert [u.id for u in await due_for_reminder(db_session, later)] == [user.id]


async def test_mark_reminder_sent_sets_the_date(db_session):
    user = await _seed_user(db_session)
    today = date(2026, 7, 12)

    await mark_reminder_sent(db_session, user, today)
    await db_session.refresh(user)

    assert user.reminder_last_sent_on == today


async def test_due_for_reminder_excludes_opted_out_user(db_session):
    await _seed_user(db_session, tg_user_id=1, reminder_time=None)

    due = await due_for_reminder(db_session, BERLIN_SUMMER_NOON)

    assert due == []


async def test_due_for_reminder_excludes_time_not_reached_yet(db_session):
    await _seed_user(db_session, tg_user_id=1, reminder_time=time(18, 0))

    due = await due_for_reminder(db_session, BERLIN_SUMMER_NOON)  # 12:00 < 18:00

    assert due == []


async def test_due_for_reminder_includes_time_already_reached(db_session):
    user = await _seed_user(db_session, tg_user_id=1, reminder_time=time(8, 0))

    due = await due_for_reminder(db_session, BERLIN_SUMMER_NOON)  # 12:00 >= 08:00

    assert [u.id for u in due] == [user.id]


async def test_due_for_reminder_excludes_already_sent_today(db_session):
    today = BERLIN_SUMMER_NOON.date()
    await _seed_user(
        db_session, tg_user_id=1, reminder_time=time(8, 0), reminder_last_sent_on=today
    )

    due = await due_for_reminder(db_session, BERLIN_SUMMER_NOON)

    assert due == []


async def test_due_for_reminder_includes_sent_on_a_previous_day(db_session):
    yesterday = BERLIN_SUMMER_NOON.date() - timedelta(days=1)
    user = await _seed_user(
        db_session, tg_user_id=1, reminder_time=time(8, 0), reminder_last_sent_on=yesterday
    )

    due = await due_for_reminder(db_session, BERLIN_SUMMER_NOON)

    assert [u.id for u in due] == [user.id]


async def test_render_reminder_message_matches_dashboard_numbers(db_session):
    user = await _seed_user(db_session, ui_lang="en")
    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Welche Farben hat die deutsche Flagge?",
        options=["Schwarz-Rot-Gold", "Blau-Weiß", "Grün-Weiß-Rot", "Schwarz-Rot-Grün"],
        correct_index=0,
        catalog_version="test",
    )
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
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

    now = BERLIN_SUMMER_NOON
    dashboard = await build_dashboard(db_session, user, now)

    text = await render_reminder_message(db_session, user, now)

    assert text == t("en", "reminder_daily").format(
        streak=dashboard.streak_days, due=dashboard.due_count
    )


async def test_reminder_due_count_leaves_out_questions_with_3_practice_answers_today(db_session):
    user = await _seed_user(db_session, ui_lang="en")
    now = BERLIN_SUMMER_NOON
    for number in (1, 2):
        question = Question(
            catalog_number=number,
            scope="general",
            text_de="Frage?",
            options=["a", "b", "c", "d"],
            correct_index=0,
            catalog_version="test",
        )
        db_session.add(question)
        await db_session.commit()
        await db_session.refresh(question)
        db_session.add(
            SrsState(user_id=user.id, question_id=question.id, due_at=now - timedelta(hours=1))
        )
        answers = 3 if number == 1 else 1
        for _ in range(answers):
            db_session.add(
                Attempt(
                    user_id=user.id,
                    question_id=question.id,
                    mode="practice",
                    chosen_option=1,
                    is_correct=False,
                    answered_at=now - timedelta(hours=2),
                )
            )
        await db_session.commit()

    text = await render_reminder_message(db_session, user, now)

    assert text == t("en", "reminder_daily").format(streak=1, due=1)


# --- one-tap reminder offer (issue #20, UX review F4) -------------------------


def test_should_offer_reminder_true_when_opted_out_and_never_offered():
    user = User(tg_user_id=1, reminder_time=None, reminder_offered_at=None)
    assert should_offer_reminder(user) is True


def test_should_offer_reminder_false_when_already_opted_in():
    user = User(tg_user_id=1, reminder_time=time(8, 0), reminder_offered_at=None)
    assert should_offer_reminder(user) is False


def test_should_offer_reminder_false_when_already_offered_before():
    user = User(
        tg_user_id=1,
        reminder_time=None,
        reminder_offered_at=datetime(2026, 7, 1, tzinfo=UTC),
    )
    assert should_offer_reminder(user) is False


async def test_mark_reminder_offered_sets_the_timestamp(db_session):
    user = await _seed_user(db_session)
    sent_at = datetime(2026, 7, 12, 9, 0, tzinfo=UTC)

    await mark_reminder_offered(db_session, user, sent_at)
    await db_session.refresh(user)

    assert user.reminder_offered_at == sent_at


async def test_due_for_reminder_query_shape_scales_with_multiple_users(db_session):
    """Sanity check the query returns a plain list of ORM User rows (not
    tuples/rows), so callers can use `.tg_user_id`, `.ui_lang` etc. directly.
    """
    await _seed_user(db_session, tg_user_id=1, reminder_time=time(8, 0))
    await _seed_user(db_session, tg_user_id=2, reminder_time=time(9, 0))

    due = await due_for_reminder(db_session, BERLIN_SUMMER_NOON)

    assert {u.tg_user_id for u in due} == {1, 2}
    assert all(isinstance(u, User) for u in due)
