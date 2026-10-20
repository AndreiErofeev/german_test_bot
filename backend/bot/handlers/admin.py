"""`/admin`: the owner's menu (ADMIN_USER_ID only), starting with usage stats.

Anyone else gets exactly what an unknown command or button gets: no reply, no
log line. The user id is checked again on every callback.
"""

from __future__ import annotations

from datetime import UTC, datetime

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.admin_stats import AdminStats, build_admin_stats
from backend.core.berlin_time import BERLIN_TZ
from backend.core.config import get_settings

ADMIN_CALLBACK_PREFIX = "admin:"
STATS_CALLBACK = "admin:stats"
ADS_CALLBACK = "admin:ads"


def is_admin(tg_user_id: int | None) -> bool:
    """True only for the configured ADMIN_USER_ID; always False when it is unset."""
    admin_id = get_settings().admin_user_id
    return admin_id is not None and tg_user_id == admin_id


def _keyboard(rows: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=text, callback_data=data)] for text, data in rows
        ]
    )


# One button per admin section: add a pair here to extend the menu.
MENU_BUTTONS = [("Stats", STATS_CALLBACK), ("Ads", ADS_CALLBACK)]


def format_admin_stats(stats: AdminStats, now: datetime) -> str:
    """Render the stats as one plain-text message."""
    langs = ", ".join(f"{lang} {n}" for lang, n in sorted(stats.users_by_ui_lang.items()))
    pass_rate = "n/a" if stats.pass_rate is None else f"{round(stats.pass_rate * 100)}%"
    return "\n".join(
        [
            "Stats",
            f"Users: {stats.users_total} (onboarded {stats.users_onboarded}, "
            f"new 7d {stats.users_new_7d}, 30d {stats.users_new_30d})",
            f"Active: today {stats.active_today}, 7d {stats.active_7d}, 30d {stats.active_30d}",
            f"Practice answers: today {stats.practice_today}, 7d {stats.practice_7d}",
            f"Exams finished: 7d {stats.exams_7d}, all {stats.exams_total}, pass rate {pass_rate}",
            f"UI language: {langs or 'n/a'}",
            f"Reminder on: {stats.reminders_on}",
            f"Feedback new: {stats.feedback_new}",
            f"Updated {now.astimezone(BERLIN_TZ):%Y-%m-%d %H:%M:%S} Berlin",
        ]
    )


async def handle_admin_command(message: Message) -> None:
    if message.chat.type != "private" or not is_admin(
        message.from_user.id if message.from_user else None
    ):
        return
    await message.answer("Admin", reply_markup=_keyboard(MENU_BUTTONS))


async def handle_admin_stats(callback: CallbackQuery, session: AsyncSession) -> None:
    if not is_admin(callback.from_user.id):
        return
    try:
        now = datetime.now(UTC)
        text = format_admin_stats(await build_admin_stats(session, now), now)
        keyboard = _keyboard([("Refresh", STATS_CALLBACK)])
        if isinstance(callback.message, Message):
            try:
                await callback.message.edit_text(text, reply_markup=keyboard)
            except TelegramBadRequest as error:
                if "message is not modified" not in str(error):
                    raise
        else:
            # The menu message is too old for the Bot API to give it to us.
            await callback.bot.send_message(callback.from_user.id, text, reply_markup=keyboard)
    finally:
        await callback.answer()


def register_admin_handlers(router: Router) -> None:
    router.message.register(handle_admin_command, Command("admin"))
    router.callback_query.register(handle_admin_stats, F.data == STATS_CALLBACK)
