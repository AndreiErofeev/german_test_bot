"""backend.bot.scheduler (issue #13): the reminder send-batch and the
background loop. All clock/sleep injected - no real sleeps beyond trivial,
no real Telegram (tests/telegram_fakes.py RecordingSession, which can
simulate a user having blocked the bot).
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, time
from zoneinfo import ZoneInfo

from aiogram import Bot
from aiogram.methods import SendMessage

from backend.bot.scheduler import run_reminder_scheduler, send_due_reminders
from backend.core.i18n import t
from backend.core.models import User
from tests.telegram_fakes import RecordingSession, make_bot

BERLIN_SUMMER_NOON = datetime(2026, 7, 12, 12, 0, tzinfo=ZoneInfo("Europe/Berlin"))


class _NoSleep:
    """Injected sleep: records requested delays, never actually waits."""

    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.delays.append(seconds)


async def _seed_user(db_session, tg_user_id: int, **overrides) -> User:
    defaults = dict(
        tg_user_id=tg_user_id,
        ui_lang="en",
        translation_lang="none",
        bundesland="BY",
        reminder_time=time(8, 0),
    )
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def test_sends_localized_reminder_and_marks_sent(db_session, db_sessionmaker):
    user = await _seed_user(db_session, 101, ui_lang="ru")
    bot = make_bot()
    sleep = _NoSleep()

    sent = await send_due_reminders(bot, db_sessionmaker, now=BERLIN_SUMMER_NOON, sleep_fn=sleep)

    assert sent == 1
    messages = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(messages) == 1
    assert messages[0].chat_id == 101
    assert messages[0].text == t("ru", "reminder_daily").format(streak=0, due=0)
    await db_session.refresh(user)
    assert user.reminder_last_sent_on == BERLIN_SUMMER_NOON.date()
    await bot.session.close()


async def test_second_run_same_day_sends_nothing(db_session, db_sessionmaker):
    """Once-per-day semantics, restart-safe by construction: the state is
    reminder_last_sent_on in the DB, so a second batch (same day - e.g.
    after a restart) finds nobody due."""
    await _seed_user(db_session, 101)
    bot = make_bot()
    sleep = _NoSleep()

    first = await send_due_reminders(bot, db_sessionmaker, now=BERLIN_SUMMER_NOON, sleep_fn=sleep)
    second = await send_due_reminders(bot, db_sessionmaker, now=BERLIN_SUMMER_NOON, sleep_fn=sleep)

    assert (first, second) == (1, 0)
    messages = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(messages) == 1
    await bot.session.close()


async def test_opted_out_user_gets_nothing(db_session, db_sessionmaker):
    await _seed_user(db_session, 101, reminder_time=None)
    bot = make_bot()

    sent = await send_due_reminders(
        bot, db_sessionmaker, now=BERLIN_SUMMER_NOON, sleep_fn=_NoSleep()
    )

    assert sent == 0
    assert [c for c in bot.session.calls if isinstance(c, SendMessage)] == []
    await bot.session.close()


async def test_blocked_user_is_opted_out_and_batch_continues(db_session, db_sessionmaker, caplog):
    """Acceptance criterion: blocked-bot users are marked (reminder_time
    NULL -> skipped on every later tick) without errors, and the rest of the
    batch still goes out."""
    blocked = await _seed_user(db_session, 101)
    fine = await _seed_user(db_session, 102)
    bot = make_bot()
    bot.session.blocked_chat_ids.add(101)

    with caplog.at_level(logging.INFO, logger="backend.bot.scheduler"):
        sent = await send_due_reminders(
            bot, db_sessionmaker, now=BERLIN_SUMMER_NOON, sleep_fn=_NoSleep()
        )

    assert sent == 1
    messages = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert [m.chat_id for m in messages] == [101, 102]  # blocked attempt, then success
    await db_session.refresh(blocked)
    await db_session.refresh(fine)
    assert blocked.reminder_time is None  # marked: never tried again
    assert blocked.reminder_last_sent_on is None
    assert fine.reminder_last_sent_on == BERLIN_SUMMER_NOON.date()
    assert "opting them out" in caplog.text
    await bot.session.close()


class _ExplodingSession(RecordingSession):
    """sendMessage to a designated chat raises a non-Telegram error."""

    def __init__(self, exploding_chat_id: int) -> None:
        super().__init__()
        self._exploding_chat_id = exploding_chat_id

    async def make_request(self, bot, method, timeout=None):
        if isinstance(method, SendMessage) and method.chat_id == self._exploding_chat_id:
            raise RuntimeError("boom")
        return await super().make_request(bot, method, timeout)


async def test_unexpected_send_error_is_logged_and_batch_continues(
    db_session, db_sessionmaker, caplog
):
    failing = await _seed_user(db_session, 101)
    fine = await _seed_user(db_session, 102)
    bot = Bot(token="123456:TEST-TOKEN", session=_ExplodingSession(101))

    with caplog.at_level(logging.ERROR, logger="backend.bot.scheduler"):
        sent = await send_due_reminders(
            bot, db_sessionmaker, now=BERLIN_SUMMER_NOON, sleep_fn=_NoSleep()
        )

    assert sent == 1
    await db_session.refresh(failing)
    await db_session.refresh(fine)
    # Transient failure: NOT marked sent (retried on a later tick), NOT opted out.
    assert failing.reminder_last_sent_on is None
    assert failing.reminder_time == time(8, 0)
    assert fine.reminder_last_sent_on == BERLIN_SUMMER_NOON.date()
    assert "Reminder send failed" in caplog.text
    await bot.session.close()


async def test_batch_sleeps_with_jitter_between_sends(db_session, db_sessionmaker):
    """Broadcast batching (design §6): sequential sends with a small
    jitter/sleep between them, far under Telegram's ~30 msg/s."""
    for tg_id in (101, 102, 103):
        await _seed_user(db_session, tg_id)
    bot = make_bot()
    sleep = _NoSleep()

    sent = await send_due_reminders(bot, db_sessionmaker, now=BERLIN_SUMMER_NOON, sleep_fn=sleep)

    assert sent == 3
    assert len(sleep.delays) == 3  # one per send
    assert all(0.0 < delay < 1.0 for delay in sleep.delays)
    await bot.session.close()


async def test_scheduler_loop_ticks_then_sleeps_the_interval(db_session, db_sessionmaker):
    """One loop iteration: a batch runs, then the loop sleeps tick_interval.
    The injected sleep cancels the loop at the first interval-length sleep
    so the test terminates immediately."""
    # `run_reminder_scheduler` takes no `now` (unlike `send_due_reminders`),
    # so this is the one test in this file that reads the real Berlin
    # wall-clock. `due_for_reminder` selects on `reminder_time <=
    # current_time`, so the default 08:00 seed makes the user due only when
    # the suite happens to run after 08:00 Berlin - the test failed when run
    # after midnight. Midnight is due at every wall-clock time.
    await _seed_user(db_session, 101, reminder_time=time(0, 0))
    bot = make_bot()

    class _CancelAtTickSleep(_NoSleep):
        async def __call__(self, seconds: float) -> None:
            await super().__call__(seconds)
            if seconds == 5.0:  # the tick interval below; jitter sleeps are < 1s
                raise asyncio.CancelledError

    sleep = _CancelAtTickSleep()
    try:
        await run_reminder_scheduler(bot, db_sessionmaker, tick_interval=5.0, sleep_fn=sleep)
    except asyncio.CancelledError:
        pass

    messages = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(messages) == 1
    assert sleep.delays[-1] == 5.0
    await bot.session.close()


async def test_scheduler_loop_survives_a_failing_tick(caplog):
    """A tick that blows up (e.g. DB briefly down) is logged and the loop
    keeps going - it must not silently die."""
    bot = make_bot()

    def broken_sessionmaker():
        raise RuntimeError("db down")

    class _StopAfterTwoTicks(_NoSleep):
        async def __call__(self, seconds: float) -> None:
            await super().__call__(seconds)
            if len(self.delays) == 2:
                raise asyncio.CancelledError

    sleep = _StopAfterTwoTicks()
    with caplog.at_level(logging.ERROR, logger="backend.bot.scheduler"):
        try:
            await run_reminder_scheduler(
                bot, broken_sessionmaker, tick_interval=5.0, sleep_fn=sleep
            )
        except asyncio.CancelledError:
            pass

    # Two interval sleeps happened -> the loop survived the first failure.
    assert sleep.delays == [5.0, 5.0]
    assert caplog.text.count("Reminder scheduler tick failed") == 2
    await bot.session.close()
