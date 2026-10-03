"""Blocks inline-button taps from users with no row (QA 2026-10-02 #4).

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

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery
from sqlalchemy import select

from backend.core.i18n import UI_LANGS, t
from backend.core.models import User

ONBOARDING_ENTRY_PREFIX = "onb:ui:"
DELETE_CONFIRM_YES = "delme:yes"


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
            ui_lang = await data["session"].scalar(
                select(User.ui_lang).where(User.tg_user_id == event.from_user.id)
            )
            if ui_lang is None:
                code = event.from_user.language_code
                lang = code if code in UI_LANGS else None
                await event.answer(t(lang, "needs_onboarding"))
                return None
        return await handler(event, data)
