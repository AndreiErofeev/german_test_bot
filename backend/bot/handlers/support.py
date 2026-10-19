"""Support replies. In the admin group (``FEEDBACK_CHAT_ID``) the admin
Replies to a bot message, and the bot DMs the answer to the user the message
concerns, then posts a receipt as a reply to the admin's message. In the DM,
a user's Reply to a support answer goes back into the group thread. Other DM
messages are not touched. See backend.core.support. Unset
``FEEDBACK_CHAT_ID`` = feature off.
"""

from __future__ import annotations

import html
import logging

from aiogram import Bot, Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message, ReplyParameters
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.feedback import resolve_thread_user, submit_feedback
from backend.core.i18n import effective_lang, t
from backend.core.support import (
    MAX_MESSAGE_LEN,
    cut_to_fit,
    latest_group_message,
    log_group_migrated,
    post_in_group,
    receipt_text,
    send_answer,
    tg_len,
    thread_user,
)
from backend.core.users import get_or_create_user

USER_REPLY_TITLE = "↩️ Reply from user"
USER_REPLY_CONTEXT = "reply to support"

UNRESOLVED_NOTICE = (
    "⚠️ Can't tell who this is for. Reply to the original feedback message, "
    "or use /reply &lt;user id&gt; &lt;text&gt;."
)
REPLY_USAGE = "Usage: /reply &lt;user id&gt; &lt;text&gt;"
NO_TEXT_NOTICE = "⚠️ Nothing sent: only text (or a caption) can be sent."

logger = logging.getLogger(__name__)


def in_admin_group(message: Message) -> bool:
    """Whether the message is in the admin group."""
    chat_id = get_settings().feedback_chat_id
    return chat_id is not None and message.chat.id == chat_id


def _replies_to_bot(message: Message, bot: Bot) -> bool:
    """Whether the message is a non-command Reply to this bot's message."""
    reply = message.reply_to_message
    return (
        reply is not None
        and reply.from_user is not None
        and reply.from_user.id == bot.id
        and not (message.text or "").startswith("/")
    )


def is_admin_reply(message: Message, bot: Bot) -> bool:
    """Whether the message is a non-command Reply to a bot message in the admin group."""
    return in_admin_group(message) and _replies_to_bot(message, bot)


async def handle_admin_reply(message: Message, session: AsyncSession, bot: Bot) -> None:
    reply = message.reply_to_message
    tg_user_id = await resolve_thread_user(session, message.chat.id, reply.message_id, reply.text)
    if tg_user_id is None:
        await _notice(bot, message, UNRESOLVED_NOTICE)
        return
    text = (message.text or message.caption or "").strip()
    if not text:
        await _notice(bot, message, NO_TEXT_NOTICE)
        return
    delivery = await send_answer(bot, session, tg_user_id, text)
    await post_in_group(
        bot,
        session,
        message.chat.id,
        receipt_text(tg_user_id, delivery),
        tg_user_id=tg_user_id,
        reply_to_message_id=message.message_id,
    )


async def is_user_reply(message: Message, session: AsyncSession, bot: Bot) -> bool:
    """Whether the message is a DM text Reply to a support answer sent to this user."""
    if not (
        get_settings().feedback_chat_id is not None
        and message.chat.type == "private"
        and message.text
        and _replies_to_bot(message, bot)
    ):
        return False
    replied_id = message.reply_to_message.message_id
    return await thread_user(session, message.chat.id, replied_id) == message.from_user.id


async def handle_user_reply(message: Message, session: AsyncSession, bot: Bot) -> None:
    group_id = get_settings().feedback_chat_id
    user = await get_or_create_user(session, message.from_user.id)
    # Read before posting: a failed post can roll back and expire `user`.
    lang = effective_lang(user.ui_lang, message.from_user.language_code)
    await submit_feedback(
        session,
        bot=bot,
        feedback_chat_id=group_id,
        user=user,
        first_name=message.from_user.first_name,
        username=message.from_user.username,
        context=USER_REPLY_CONTEXT,
        text=message.text,
        title=USER_REPLY_TITLE,
        reply_to_message_id=await latest_group_message(session, group_id, user.tg_user_id),
    )
    await message.answer(t(lang, "support_reply_sent"))


async def handle_reply_command(
    message: Message, command: CommandObject, session: AsyncSession, bot: Bot
) -> None:
    """`/reply <user id> <text>`: answer a user without a message to reply to.
    The echo is a new post in the group, so the group stays the record."""
    parts = (command.args or "").split(None, 1)
    if len(parts) < 2 or not parts[0].isdigit():
        await _notice(bot, message, REPLY_USAGE)
        return
    tg_user_id, text = int(parts[0]), parts[1].strip()
    delivery = await send_answer(bot, session, tg_user_id, text)
    receipt = receipt_text(tg_user_id, delivery)
    echo, _ = cut_to_fit(text, MAX_MESSAGE_LEN - tg_len(f"{receipt}\n\n"))
    await post_in_group(
        bot,
        session,
        message.chat.id,
        f"{receipt}\n\n{html.escape(echo)}",
        tg_user_id=tg_user_id,
    )


async def ignore_admin_group_message(message: Message) -> None:
    """Swallow an admin-group message no support handler takes. The one
    kept trace: Telegram's notice that the group got a new chat id."""
    if message.migrate_to_chat_id is not None:
        log_group_migrated(message.migrate_to_chat_id)


async def _notice(bot: Bot, message: Message, text: str) -> None:
    """Tell the admin, as a reply in the group, why nothing was sent."""
    try:
        await bot.send_message(
            message.chat.id,
            text,
            reply_parameters=ReplyParameters(
                message_id=message.message_id, allow_sending_without_reply=True
            ),
        )
    except Exception:
        logger.exception("Failed to post a support notice to the admin group.")


def register_support_handlers(router: Router) -> None:
    router.message.register(handle_admin_reply, is_admin_reply)
    router.message.register(handle_reply_command, Command("reply"), in_admin_group)
    router.message.register(handle_user_reply, is_user_reply)
    # Anything else in the admin group stops here: no user handler runs there.
    router.message.register(ignore_admin_group_message, in_admin_group)
