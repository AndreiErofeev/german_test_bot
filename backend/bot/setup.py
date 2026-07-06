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
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.bot.handlers import create_router
from backend.bot.session_middleware import DbSessionMiddleware
from backend.core.db import AsyncSessionLocal


def build_dispatcher(
    sessionmaker: async_sessionmaker[AsyncSession] | None = None,
) -> Dispatcher:
    """`sessionmaker` defaults to the app's real engine; tests pass their own
    (per-test engine) sessionmaker to avoid cross-event-loop asyncpg errors.
    """
    dp = Dispatcher()
    dp.update.outer_middleware(DbSessionMiddleware(sessionmaker or AsyncSessionLocal))
    dp.include_router(create_router())
    return dp


def build_bot(token: str) -> Bot | None:
    """Returns None (instead of raising) if the token is malformed."""
    try:
        return Bot(token=token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    except TokenValidationError:
        return None
