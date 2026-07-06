"""Idempotency guard for in-place message edits.

Telegram may deliver the same callback query twice (double-tap before the
edit lands, or redelivery after an answerCallbackQuery timeout). The second
handler run recomputes the exact same edit, which the Bot API rejects with
400 "message is not modified". Since our handlers always change a message's
content/markup when acting on it for the first time, that rejection *is* the
already-handled signal — a natural test-and-set, with Telegram holding the
authoritative message state.
"""

from __future__ import annotations

from collections.abc import Awaitable

from aiogram.exceptions import TelegramBadRequest


async def try_edit(edit: Awaitable) -> bool:
    """Await a message-edit call; False means it was a no-op duplicate.

    Any other Bot API error propagates unchanged.
    """
    try:
        await edit
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc):
            return False
        raise
    return True
