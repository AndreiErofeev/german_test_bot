"""Support replies: the admin answers a user from the private admin group
(``FEEDBACK_CHAT_ID``), and the user answers back by a Reply to that answer.

``support_threads`` maps each bot message in the group (feedback post,
receipt, forwarded user reply, /reply echo) and each support answer in a
user's DM to the Telegram user it concerns. The bot only appends to the
group: it never edits or deletes there. Delivery failures are reported in
the group and never raised.
"""

from __future__ import annotations

import html
import logging
from typing import NamedTuple

from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramMigrateToChat,
)
from aiogram.types import ReplyParameters
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.i18n import effective_lang, t
from backend.core.models import SupportThread, User

logger = logging.getLogger(__name__)

# Telegram's text message limit, in UTF-16 code units.
MAX_MESSAGE_LEN = 4096


def tg_len(text: str) -> int:
    """Length as Telegram counts it: UTF-16 code units."""
    return len(text.encode("utf-16-le")) // 2


def cut_to_fit(text: str, room: int) -> tuple[str, bool]:
    """`text` cut to `room` Telegram units with "…" at the end, and whether
    it was cut. Cuts between code points, so never inside a surrogate pair."""
    if tg_len(text) <= room:
        return text, False
    kept, used = [], 0
    for char in text:
        used += 2 if ord(char) > 0xFFFF else 1
        if used > room - 1:
            break
        kept.append(char)
    return "".join(kept) + "…", True


class Delivery(NamedTuple):
    """Outcome of one support answer: failure reason (None = sent), and
    whether the text was cut to fit."""

    failure: str | None
    truncated: bool


async def record_thread(
    session: AsyncSession, chat_id: int, message_id: int, tg_user_id: int
) -> None:
    """Map a bot message to its user. A failure is logged, not raised.

    The insert runs in a savepoint, so a failed insert rolls back only
    itself and expires nothing. A failed commit needs a full rollback to
    keep the session usable; that expires loaded objects, so callers read
    what they need before they post.
    """
    try:
        async with session.begin_nested():
            session.add(
                SupportThread(chat_id=chat_id, message_id=message_id, tg_user_id=tg_user_id)
            )
    except Exception:
        logger.exception("Failed to record support thread %s/%s.", chat_id, message_id)
        return
    try:
        await session.commit()
    except Exception:
        await session.rollback()
        logger.exception("Failed to commit support thread %s/%s.", chat_id, message_id)


async def thread_user(session: AsyncSession, chat_id: int, message_id: int) -> int | None:
    """The user a recorded bot message concerns, or None."""
    return await session.scalar(
        select(SupportThread.tg_user_id).where(
            SupportThread.chat_id == chat_id, SupportThread.message_id == message_id
        )
    )


async def latest_group_message(session: AsyncSession, chat_id: int, tg_user_id: int) -> int | None:
    """The newest recorded bot message in the group for this user, or None."""
    return await session.scalar(
        select(func.max(SupportThread.message_id)).where(
            SupportThread.chat_id == chat_id, SupportThread.tg_user_id == tg_user_id
        )
    )


def log_group_migrated(new_chat_id: int) -> None:
    """Log that the admin group got a new chat id, which FEEDBACK_CHAT_ID must take."""
    logger.error(
        "The admin group became a supergroup with chat id %s: set FEEDBACK_CHAT_ID to it.",
        new_chat_id,
    )


async def post_in_group(
    bot: Bot,
    session: AsyncSession,
    chat_id: int,
    text: str,
    *,
    tg_user_id: int,
    reply_to_message_id: int | None = None,
) -> bool:
    """Post to the admin group and record the post. Returns whether it was
    posted; a failure is logged at error level, not raised."""
    reply = (
        ReplyParameters(message_id=reply_to_message_id, allow_sending_without_reply=True)
        if reply_to_message_id is not None
        else None
    )
    try:
        sent = await bot.send_message(chat_id, text, reply_parameters=reply)
    except TelegramMigrateToChat as error:
        log_group_migrated(error.migrate_to_chat_id)
        return False
    except Exception:
        logger.exception("Failed to post to the admin group.")
        return False
    await record_thread(session, chat_id, sent.message_id, tg_user_id)
    return True


# Bot API error text -> receipt reason, first match wins.
_FAILURE_REASONS = (
    ("blocked", "blocked the bot"),
    ("deactivated", "account deleted"),
    ("initiate", "user never started the bot"),
    ("chat not found", "chat not found"),
)


def failure_reason(error_message: str) -> str:
    """A short receipt reason for a Bot API delivery error."""
    lowered = error_message.lower()
    for marker, reason in _FAILURE_REASONS:
        if marker in lowered:
            return reason
    return f"other: {error_message}"


async def send_answer(bot: Bot, session: AsyncSession, tg_user_id: int, text: str) -> Delivery:
    """DM a support answer to the user and record it.

    Args:
        bot: the bot that sends the DM.
        session: DB session for the user's language and the routing row.
        tg_user_id: the recipient.
        text: the admin's text, sent verbatim (HTML-escaped, cut to fit).

    Returns the Delivery for the receipt.
    """
    ui_lang = await session.scalar(select(User.ui_lang).where(User.tg_user_id == tg_user_id))
    lang = effective_lang(ui_lang, None)
    header = t(lang, "support_reply_header")
    hint = t(lang, "support_reply_hint")
    body, truncated = cut_to_fit(text, MAX_MESSAGE_LEN - tg_len(f"{header}\n\n\n\n{hint}"))
    try:
        sent = await bot.send_message(tg_user_id, f"{header}\n\n{html.escape(body)}\n\n{hint}")
    except (TelegramForbiddenError, TelegramBadRequest) as error:
        return Delivery(failure_reason(error.message), truncated)
    except Exception as error:
        logger.exception("Failed to send a support answer.")
        return Delivery(f"other: {type(error).__name__}", truncated)
    await record_thread(session, tg_user_id, sent.message_id, tg_user_id)
    return Delivery(None, truncated)


def receipt_text(tg_user_id: int, delivery: Delivery) -> str:
    """The group receipt for one support answer."""
    if delivery.failure is None:
        cut = " (truncated)" if delivery.truncated else ""
        return f"✅ Sent to id {tg_user_id}{cut}"
    return f"❌ Not delivered to id {tg_user_id}: {html.escape(delivery.failure)}"
