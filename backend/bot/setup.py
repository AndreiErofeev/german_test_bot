"""Factories for the aiogram Bot and Dispatcher.

Kept separate from wiring/config so tests can build a Dispatcher (with the
real handlers registered) without touching Telegram's network at all, and so
`backend.api.main` can build a Bot from a token that may be missing/invalid
without crashing the app.
"""

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.utils.token import TokenValidationError

from backend.bot.handlers import create_router


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher()
    dp.include_router(create_router())
    return dp


def build_bot(token: str) -> Bot | None:
    """Returns None (instead of raising) if the token is malformed."""
    try:
        return Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    except TokenValidationError:
        return None
