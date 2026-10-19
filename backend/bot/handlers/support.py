"""Support replies in the admin group (``FEEDBACK_CHAT_ID``): the admin
Replies to a bot message there, and the bot DMs the answer to the user the
message concerns, then posts a receipt as a reply to the admin's message.
See backend.core.support. Unset ``FEEDBACK_CHAT_ID`` = feature off.
"""

from __future__ import annotations

from aiogram import Bot, Router
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.support import post_in_group, receipt_text, send_answer, thread_user


def _in_admin_group(message: Message) -> bool:
    chat_id = get_settings().feedback_chat_id
    return chat_id is not None and message.chat.id == chat_id


def is_admin_reply(message: Message, bot: Bot) -> bool:
    """Whether the message is a non-command Reply to a bot message in the admin group."""
    reply = message.reply_to_message
    return (
        _in_admin_group(message)
        and reply is not None
        and reply.from_user is not None
        and reply.from_user.id == bot.id
        and not (message.text or "").startswith("/")
    )


async def handle_admin_reply(message: Message, session: AsyncSession, bot: Bot) -> None:
    reply = message.reply_to_message
    tg_user_id = await thread_user(session, message.chat.id, reply.message_id)
    failure = await send_answer(bot, session, tg_user_id, message.text)
    await post_in_group(
        bot,
        session,
        message.chat.id,
        receipt_text(tg_user_id, failure),
        tg_user_id=tg_user_id,
        reply_to_message_id=message.message_id,
    )


def register_support_handlers(router: Router) -> None:
    router.message.register(handle_admin_reply, is_admin_reply)
