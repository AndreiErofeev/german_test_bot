"""Factories for the aiogram Bot and Dispatcher.

Kept separate from wiring/config so tests can build a Dispatcher (with the
real handlers registered) without touching Telegram's network at all, and so
`backend.api.main` can build a Bot from a token that may be missing/invalid
without crashing the app.
"""

import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.enums import ParseMode
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo
from aiogram.utils.token import TokenValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.bot.handlers import create_router
from backend.bot.known_user_middleware import KnownUserMessageMiddleware, KnownUserMiddleware
from backend.bot.session_middleware import DbSessionMiddleware
from backend.core.db import AsyncSessionLocal
from backend.core.i18n import BOT_COMMANDS, UI_LANGS, t

logger = logging.getLogger(__name__)

# Chat menu button label (issue #10): set once for all chats at startup, so
# it can't be per-user-language; kept short and neutral.
WEBAPP_MENU_BUTTON_TEXT = "Dashboard"


def build_dispatcher(
    sessionmaker: async_sessionmaker[AsyncSession] | None = None,
) -> Dispatcher:
    """`sessionmaker` defaults to the app's real engine; tests pass their own
    (per-test engine) sessionmaker to avoid cross-event-loop asyncpg errors.
    """
    dp = Dispatcher()
    dp.update.outer_middleware(DbSessionMiddleware(sessionmaker or AsyncSessionLocal))
    dp.message.outer_middleware(KnownUserMessageMiddleware())
    dp.callback_query.outer_middleware(KnownUserMiddleware())
    dp.include_router(create_router())
    return dp


def build_bot(token: str, api_base: str = "") -> Bot | None:
    """Returns None (instead of raising) if the token is malformed.

    `api_base` points the bot at another Bot API server (the local Telegram
    emulator); empty means the real Telegram API.
    """
    session = AiohttpSession(api=TelegramAPIServer.from_base(api_base)) if api_base else None
    try:
        return Bot(
            token=token, session=session, default=DefaultBotProperties(parse_mode=ParseMode.HTML)
        )
    except TokenValidationError:
        return None


async def set_webapp_menu_button(bot: Bot, webapp_url: str) -> None:
    """Point the bot's default chat menu button at the Mini App (issue #10).

    Called once at startup when `settings.webapp_url` is configured; the
    caller decides what to do if the Bot API call itself fails.
    """
    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(
            text=WEBAPP_MENU_BUTTON_TEXT, web_app=WebAppInfo(url=webapp_url)
        )
    )


def _bot_commands_for_lang(lang: str) -> list[BotCommand]:
    return [
        BotCommand(command=cmd, description=t(lang, f"cmd_{cmd}_desc")) for cmd in BOT_COMMANDS
    ]


async def set_bot_commands(bot: Bot) -> None:
    """Register the Telegram command menu (issue #17, UX review F1) so
    /exam, /stats, /reminder etc. are discoverable instead of invisible.

    Default scope carries German descriptions (Telegram's fallback for any
    client language without its own override); en/ru/tr each get a
    `language_code`-scoped set so users see the menu in their own UI
    language. `/timetravel` (debug) is deliberately excluded via
    `BOT_COMMANDS`. Called once at startup; the caller decides what to do if
    the Bot API call itself fails.
    """
    await bot.set_my_commands(_bot_commands_for_lang("de"))
    for lang in UI_LANGS:
        if lang == "de":
            continue
        await bot.set_my_commands(_bot_commands_for_lang(lang), language_code=lang)


async def set_bot_descriptions(bot: Bot) -> None:
    """Set the bot description (empty-chat text) and short description
    (profile page, share links): English by default, plus a
    `language_code`-scoped override per UI language. Called once at startup.
    A failing call is logged and skipped so the other languages still go out.
    """
    for language_code in (None, *UI_LANGS):
        lang = language_code or "en"
        calls = (
            ("description", bot.set_my_description(t(lang, "bot_description"), language_code)),
            (
                "short description",
                bot.set_my_short_description(t(lang, "bot_short_description"), language_code),
            ),
        )
        for name, call in calls:
            try:
                await call
            except Exception:
                logger.exception("Failed to set bot %s for language %s.", name, language_code)
