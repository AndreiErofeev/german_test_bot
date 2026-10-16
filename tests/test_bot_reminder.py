"""`/reminder` command (issue #13, design §6): localized time-picker with a
fixed set of hour buttons (Europe/Berlin wall-clock, no free-text parsing)
plus an "off" opt-out; choices persist via backend.core.reminders.
"""

from __future__ import annotations

from datetime import time

from aiogram.methods import EditMessageText, SendMessage
from sqlalchemy import select

from backend.bot.setup import build_dispatcher
from backend.core.i18n import t
from backend.core.models import User
from backend.core.reminders import REMINDER_HOUR_CHOICES
from tests.telegram_fakes import callback_update, make_bot, message_update

TG_USER_ID = 4242


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=TG_USER_ID, ui_lang="en", translation_lang="none", bundesland="BY")
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def test_reminder_command_shows_hour_choices_and_off(db_session, db_sessionmaker):
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/reminder"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t("en", "reminder_prompt")
    buttons = [btn for row in sent[0].reply_markup.inline_keyboard for btn in row]
    hour_buttons = [b for b in buttons if b.callback_data.startswith("rem:set:")]
    assert [b.callback_data for b in hour_buttons] == [
        f"rem:set:{hour}" for hour in REMINDER_HOUR_CHOICES
    ]
    assert [b.text for b in hour_buttons] == [f"{hour:02d}:00" for hour in REMINDER_HOUR_CHOICES]
    off_buttons = [b for b in buttons if b.callback_data == "rem:off"]
    assert len(off_buttons) == 1
    assert off_buttons[0].text == t("en", "reminder_off")
    await bot.session.close()


async def test_reminder_command_is_localized(db_session, db_sessionmaker):
    await _seed_user(db_session, ui_lang="tr")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/reminder"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[0].text == t("tr", "reminder_prompt")
    await bot.session.close()


async def test_choosing_an_hour_stores_wall_clock_time_and_confirms(db_session, db_sessionmaker):
    user = await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=TG_USER_ID,
            message_id=10,
            data="rem:set:20",
            text=t("en", "reminder_prompt"),
        ),
    )

    await db_session.refresh(user)
    assert user.reminder_time == time(20, 0)
    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[0].text == t("en", "reminder_set").format(time="20:00")
    await bot.session.close()


async def test_off_clears_the_reminder(db_session, db_sessionmaker):
    user = await _seed_user(db_session, reminder_time=time(8, 0))
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=TG_USER_ID,
            message_id=10,
            data="rem:off",
            text=t("en", "reminder_prompt"),
        ),
    )

    await db_session.refresh(user)
    assert user.reminder_time is None
    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[0].text == t("en", "reminder_cleared")
    await bot.session.close()


async def test_default_is_opted_out(db_session, db_sessionmaker):
    """A user who never ran /reminder has reminder_time NULL (opted out)."""
    db_session.add(User(tg_user_id=77, ui_lang="de"))
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=77, text="/reminder"))

    result = await db_session.execute(select(User).where(User.tg_user_id == 77))
    user = result.scalar_one()
    assert user.reminder_time is None
    assert user.reminder_last_sent_on is None
    await bot.session.close()
