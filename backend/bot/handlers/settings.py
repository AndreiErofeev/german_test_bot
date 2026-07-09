"""`/translations` command: per-user on/off toggle for the practice
question's translation blockquote (issue #6, `User.show_translations`).
"""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.bot.handlers.practice import REAL_TRANSLATION_LANGS
from backend.core.i18n import t
from backend.core.users import get_or_create_user


async def handle_translations_toggle(message: Message, session: AsyncSession) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    user.show_translations = not user.show_translations
    await session.commit()

    reply = t(user.ui_lang, "translations_on" if user.show_translations else "translations_off")
    if user.show_translations and user.translation_lang not in REAL_TRANSLATION_LANGS:
        reply += "\n" + t(user.ui_lang, "translations_no_lang")
    await message.answer(reply)


def register_settings_handlers(router: Router) -> None:
    router.message.register(handle_translations_toggle, Command("translations"))
