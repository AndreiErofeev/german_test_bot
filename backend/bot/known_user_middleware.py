"""Blocks inline-button taps and commands from users with no UI language.

Two outer middlewares: ``KnownUserMiddleware`` for callback queries (below)
and ``KnownUserMessageMiddleware`` for gated commands and /feedback replies
in private chats, which answer "finish /start" and create no data.

Callback queries (QA 2026-10-02 #4):

After ``/delete_me`` the user's old messages keep their buttons. A tap on
one of them must not bring back a user row (``get_or_create_user`` in the
handlers would) or serve a question; it only gets a "send /start" toast.
The same holds for a bare row with no UI language yet (see below). The
UI-language button is exempt: it is onboarding step 1, same as /start.
So is the /delete_me Yes button: a Mini-App-only user has a bare row and
must still be able to delete it (its handler copes with no row). The No
button is not exempt: its handler would create a row.

Registered as an outer middleware on the callback-query observer, so it
runs after ``DbSessionMiddleware`` has put the ``session`` in ``data``.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware, Bot
from aiogram.filters import Command
from aiogram.filters.command import CommandException
from aiogram.types import CallbackQuery, Message
from aiogram.types import User as TgUser
from sqlalchemy import select

from backend.bot.handlers.feedback import is_feedback_reply
from backend.core.i18n import UI_LANGS, t
from backend.core.models import User

ONBOARDING_ENTRY_PREFIX = "onb:ui:"
DELETE_CONFIRM_YES = "delme:yes"


# Commands that need a user with a UI language. /start,
# /help, /delete_me (a Mini-App-only user must be able to delete) and the
# debug command are not gated.
GATED_COMMANDS = frozenset(
    {"stats", "translations", "reminder", "land", "language", "exam", "feedback"}
)


_GATED_FILTER = Command(*sorted(GATED_COMMANDS))


async def _ui_lang_or_none(data: dict[str, Any], tg_user_id: int) -> str | None:
    """None for no row and for a bare row (no UI language yet)."""
    return await data["session"].scalar(
        select(User.ui_lang).where(User.tg_user_id == tg_user_id)
    )


def _needs_onboarding_text(tg_user: TgUser) -> str:
    """Same language for the message and the toast: the Telegram client's."""
    code = tg_user.language_code
    return t(code if code in UI_LANGS else None, "needs_onboarding")


class KnownUserMessageMiddleware(BaseMiddleware):
    """Gated commands from a user with no row or no UI language only get
    "finish /start"; no row is created and no setting changes.
    """

    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        if (
            event.chat.type == "private"
            and event.from_user is not None
            and await self._is_gated(event, data["bot"])
            and await _ui_lang_or_none(data, event.from_user.id) is None
        ):
            await event.answer(_needs_onboarding_text(event.from_user))
            return None
        return await handler(event, data)

    @staticmethod
    async def _is_gated(event: Message, bot: Bot) -> bool:
        if is_feedback_reply(event):
            return True
        if not (event.text or "").startswith("/"):
            return False
        try:
            # The handlers' own Command filter: same case and @mention rules.
            await _GATED_FILTER.parse_command(event.text, bot)
        except CommandException:
            return False
        return True


class KnownUserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[CallbackQuery, dict[str, Any]], Awaitable[Any]],
        event: CallbackQuery,
        data: dict[str, Any],
    ) -> Any:
        callback_data = event.data or ""
        if not (
            callback_data.startswith(ONBOARDING_ENTRY_PREFIX)
            or callback_data == DELETE_CONFIRM_YES
        ):
            # None for no row and for a bare row (no UI language yet): the
            # Mini App API creates a bare row on first contact, also after
            # /delete_me, and it must not revive old buttons either.
            if await _ui_lang_or_none(data, event.from_user.id) is None:
                await event.answer(_needs_onboarding_text(event.from_user))
                return None
        return await handler(event, data)
