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
import re

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import ReplyParameters
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.i18n import effective_lang, t
from backend.core.models import SupportThread, User

logger = logging.getLogger(__name__)

# Design §5's exact separator between the feedback header and the text.
SEPARATOR = "———"

# Telegram's text message limit.
MAX_MESSAGE_LEN = 4096

# The last segments of the feedback header's From line, anchored at the line
# end, so an id typed earlier in the line (in a name) cannot match.
_HEADER_ID_RE = re.compile(
    r"·\s*id\s+(\d+)\s*·\s*lang\s+\S+\s*·\s*Bundesland\s+\S+\s*$", re.MULTILINE
)


async def record_thread(
    session: AsyncSession, chat_id: int, message_id: int, tg_user_id: int
) -> None:
    """Map a bot message to its user. A failed insert is logged, not raised."""
    try:
        session.add(SupportThread(chat_id=chat_id, message_id=message_id, tg_user_id=tg_user_id))
        await session.commit()
    except Exception:
        await session.rollback()
        logger.exception("Failed to record support thread %s/%s.", chat_id, message_id)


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


def header_user_id(text: str | None) -> int | None:
    """The user id in a feedback post's header; None if absent or ambiguous.

    Only the part before the separator is read, so the body cannot supply
    an id. More than one match (a name with a line break, posted before
    names were sanitized) is refused rather than guessed.
    """
    head = (text or "").split(f"\n{SEPARATOR}", 1)[0]
    matches = _HEADER_ID_RE.findall(head)
    return int(matches[0]) if len(matches) == 1 else None


async def resolve_thread_user(
    session: AsyncSession, chat_id: int, message_id: int, text: str | None
) -> int | None:
    """The user a bot message concerns: its routing row first, else the id
    in its feedback header if that id is a known user. None if neither.
    """
    tg_user_id = await thread_user(session, chat_id, message_id)
    if tg_user_id is not None:
        return tg_user_id
    parsed = header_user_id(text)
    if parsed is None:
        return None
    return await session.scalar(select(User.tg_user_id).where(User.tg_user_id == parsed))


async def post_in_group(
    bot: Bot,
    session: AsyncSession,
    chat_id: int,
    text: str,
    *,
    tg_user_id: int,
    reply_to_message_id: int | None = None,
) -> None:
    """Post to the admin group and record the post. Failures are logged."""
    reply = (
        ReplyParameters(message_id=reply_to_message_id, allow_sending_without_reply=True)
        if reply_to_message_id is not None
        else None
    )
    try:
        sent = await bot.send_message(chat_id, text, reply_parameters=reply)
    except Exception:
        logger.exception("Failed to post to the admin group.")
        return
    await record_thread(session, chat_id, sent.message_id, tg_user_id)


async def send_answer(bot: Bot, session: AsyncSession, tg_user_id: int, text: str) -> str | None:
    """DM a support answer to the user and record it.

    Args:
        bot: the bot that sends the DM.
        session: DB session for the user's language and the routing row.
        tg_user_id: the recipient.
        text: the admin's text, sent verbatim (HTML-escaped, cut to fit).

    Returns None when sent, else a short failure reason for the receipt.
    """
    ui_lang = await session.scalar(select(User.ui_lang).where(User.tg_user_id == tg_user_id))
    lang = effective_lang(ui_lang, None)
    header = t(lang, "support_reply_header")
    hint = t(lang, "support_reply_hint")
    room = MAX_MESSAGE_LEN - len(header) - len(hint) - len("\n\n") * 2
    body = html.escape(text[:room])
    try:
        sent = await bot.send_message(tg_user_id, f"{header}\n\n{body}\n\n{hint}")
    except TelegramForbiddenError:
        return "the user blocked the bot"
    except TelegramBadRequest as error:
        if "chat not found" in error.message.lower():
            return "chat not found"
        return f"other: {error.message}"
    except Exception as error:
        logger.exception("Failed to send a support answer.")
        return f"other: {type(error).__name__}"
    await record_thread(session, tg_user_id, sent.message_id, tg_user_id)
    return None


def receipt_text(tg_user_id: int, failure: str | None) -> str:
    """The group receipt for one support answer."""
    if failure is None:
        return f"✅ Sent to id {tg_user_id}"
    return f"❌ Not delivered to id {tg_user_id}: {html.escape(failure)}"
