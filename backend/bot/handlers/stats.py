"""`/stats` command (issue #13, design §6): a compact localized readiness /
streak / due-count summary, sourced from the exact same
``backend.core.dashboard.build_dashboard`` the Mini App dashboard reads -
same numbers by construction - plus an "Open dashboard" button (only when
the Mini App is deployed, i.e. ``WEBAPP_URL`` is set).
"""

from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.dashboard import Dashboard, build_dashboard
from backend.core.i18n import t
from backend.core.users import get_or_create_user


def format_stats_text(ui_lang: str | None, dashboard: Dashboard) -> str:
    return t(ui_lang, "stats_text").format(
        readiness=round(dashboard.readiness * 100),
        streak=dashboard.streak_days,
        due=dashboard.due_count,
    )


def stats_keyboard(ui_lang: str | None, webapp_url: str) -> InlineKeyboardMarkup | None:
    if not webapp_url:
        return None
    button = InlineKeyboardButton(
        text=t(ui_lang, "open_dashboard"), web_app=WebAppInfo(url=webapp_url)
    )
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


async def handle_stats_command(message: Message, session: AsyncSession) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    dashboard = await build_dashboard(session, user)
    await message.answer(
        format_stats_text(user.ui_lang, dashboard),
        reply_markup=stats_keyboard(user.ui_lang, get_settings().webapp_url),
    )


def register_stats_handlers(router: Router) -> None:
    router.message.register(handle_stats_command, Command("stats"))
