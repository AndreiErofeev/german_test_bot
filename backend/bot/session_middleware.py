"""Opens one AsyncSession per Telegram update for handlers to use.

Registered as an *outer* middleware on the Update observer (see
``backend.bot.setup.build_dispatcher``) so it wraps every update regardless
of which handler ends up processing it. aiogram injects workflow-data values
into handlers by matching parameter names, so any handler that declares a
``session: AsyncSession`` parameter receives this session automatically.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


class DbSessionMiddleware(BaseMiddleware):
    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self._sessionmaker = sessionmaker

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self._sessionmaker() as session:
            data["session"] = session
            return await handler(event, data)
