"""`/reminder` command (issue #13, design §6): opt-in daily practice
reminder at a user-chosen hour, picked from a fixed set of buttons (no
free-text time parsing). Times are Europe/Berlin wall-clock (the audience is
in Germany) - see backend.core.reminders, which owns the stored field and
is what the background scheduler (backend.bot.scheduler) reads from.
"""

from __future__ import annotations

from datetime import time

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.bot.editing import try_edit
from backend.bot.keyboards import EMPTY_KEYBOARD, reminder_keyboard
from backend.core.i18n import t
from backend.core.reminders import set_reminder_time
from backend.core.users import get_or_create_user


async def handle_reminder_command(message: Message, session: AsyncSession) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    await message.answer(
        t(user.ui_lang, "reminder_prompt"), reply_markup=reminder_keyboard(user.ui_lang)
    )


async def handle_reminder_set(callback: CallbackQuery, session: AsyncSession) -> None:
    hour = int(callback.data.split(":")[2])
    user = await get_or_create_user(session, callback.from_user.id)
    await set_reminder_time(session, user, time(hour, 0))
    await try_edit(
        callback.message.edit_text(
            t(user.ui_lang, "reminder_set").format(time=f"{hour:02d}:00"),
            reply_markup=EMPTY_KEYBOARD,
        )
    )
    await callback.answer()


async def handle_reminder_off(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await get_or_create_user(session, callback.from_user.id)
    await set_reminder_time(session, user, None)
    await try_edit(
        callback.message.edit_text(
            t(user.ui_lang, "reminder_cleared"), reply_markup=EMPTY_KEYBOARD
        )
    )
    await callback.answer()


def register_reminder_handlers(router: Router) -> None:
    router.message.register(handle_reminder_command, Command("reminder"))
    router.callback_query.register(handle_reminder_set, F.data.startswith("rem:set:"))
    router.callback_query.register(handle_reminder_off, F.data == "rem:off")
