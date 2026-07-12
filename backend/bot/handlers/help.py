"""`/help` command (issue #17, UX review F1): a localized one-line summary of
what the bot does plus the full command list, built from the same
per-command descriptions used for the Telegram command menu
(backend.bot.setup.set_bot_commands) - one source of truth, so the two
can't drift apart.
"""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.i18n import BOT_COMMANDS, t
from backend.core.users import get_or_create_user


def format_help_text(ui_lang: str | None) -> str:
    lines = [t(ui_lang, "help_intro"), ""]
    lines += [f"/{cmd} - {t(ui_lang, f'cmd_{cmd}_desc')}" for cmd in BOT_COMMANDS]
    return "\n".join(lines)


async def handle_help_command(message: Message, session: AsyncSession) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    await message.answer(format_help_text(user.ui_lang))


def register_help_handlers(router: Router) -> None:
    router.message.register(handle_help_command, Command("help"))
