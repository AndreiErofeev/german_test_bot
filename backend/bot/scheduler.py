"""Daily reminder background loop (issue #13, design §6).

Ticks every ``tick_interval`` seconds (~60s in production); each tick sends
every currently-due user (backend.core.reminders.due_for_reminder) their
localized reminder, sequentially with a small jitter between sends to stay
far under Telegram's ~30 msg/s broadcast limit - no queue infrastructure
needed at this scale. Restart-safe by construction: all state
(``reminder_time``, ``reminder_last_sent_on``) lives in the DB, nothing here
survives only in memory.

Started alongside the bot in ``backend.api.main``'s lifespan (both dev
long-polling and prod webhook mode - reminders need to fire in production
too) and cancelled on shutdown the same way the polling task is.
"""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable
from datetime import datetime

from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.core.reminders import (
    berlin_now,
    due_for_reminder,
    mark_reminder_sent,
    render_reminder_message,
)

logger = logging.getLogger(__name__)

TICK_INTERVAL_SECONDS = 60.0
# Per-send delay: at current scale this jitter *is* the batching strategy -
# no queue infra needed to stay far under Telegram's ~30 msg/s limit.
JITTER_MIN_SECONDS = 0.05
JITTER_MAX_SECONDS = 0.15

SleepFn = Callable[[float], Awaitable[None]]


async def send_due_reminders(
    bot: Bot,
    sessionmaker: async_sessionmaker[AsyncSession],
    now: datetime | None = None,
    sleep_fn: SleepFn = asyncio.sleep,
) -> int:
    """One batch: send every currently-due user their reminder. Returns the
    count actually sent.

    A blocked bot (``TelegramForbiddenError``) marks that user opted out
    (``reminder_time = None``) and moves on; any other send failure is
    logged and skipped - since ``reminder_last_sent_on`` is only updated
    after a successful send, a transient failure is naturally retried on a
    later tick the same day. One user's failure never aborts the batch.
    """
    async with sessionmaker() as session:
        now_berlin = berlin_now(now)
        users = await due_for_reminder(session, now_berlin)
        sent = 0
        for user in users:
            try:
                text = await render_reminder_message(session, user, now_berlin)
                await bot.send_message(user.tg_user_id, text)
            except TelegramForbiddenError:
                logger.info(
                    "Reminder blocked by user tg_user_id=%s; opting them out.", user.tg_user_id
                )
                user.reminder_time = None
                await session.commit()
            except Exception:
                logger.exception("Reminder send failed for tg_user_id=%s", user.tg_user_id)
            else:
                await mark_reminder_sent(session, user, now_berlin.date())
                sent += 1
            await sleep_fn(random.uniform(JITTER_MIN_SECONDS, JITTER_MAX_SECONDS))
        return sent


async def run_reminder_scheduler(
    bot: Bot,
    sessionmaker: async_sessionmaker[AsyncSession],
    tick_interval: float = TICK_INTERVAL_SECONDS,
    sleep_fn: SleepFn = asyncio.sleep,
) -> None:
    """Forever loop, one tick every `tick_interval` seconds. A tick's own
    unexpected failure is logged and the loop continues - one bad DB hiccup
    must not silently kill all future reminders.
    """
    while True:
        try:
            await send_due_reminders(bot, sessionmaker, sleep_fn=sleep_fn)
        except Exception:
            logger.exception("Reminder scheduler tick failed.")
        await sleep_fn(tick_interval)
