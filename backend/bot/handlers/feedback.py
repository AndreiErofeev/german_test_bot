"""`/feedback` command (issue #12, design §5): a localized ForceReply prompt
whose reply lands in the `feedback` table + a best-effort post to the
private admin group, then a localized confirmation.

Matching the reply is stateless, mirroring the rest of this package's
handler conventions: a message qualifies when it replies to a message that
is (a) from the bot and (b) exactly one of the localized `/feedback` prompt
texts — no DB lookup needed to *identify* it, only to resolve which user
sent it and what to reply with.
"""

from __future__ import annotations

from aiogram import Bot, Router
from aiogram.filters import Command
from aiogram.types import ForceReply, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.feedback import build_bot_context, submit_feedback
from backend.core.i18n import UI_LANGS, t
from backend.core.users import get_or_create_user

FEEDBACK_PROMPT_TEXTS = frozenset(t(lang, "feedback_prompt") for lang in UI_LANGS)


def is_feedback_reply(message: Message) -> bool:
    """Whether the message replies to the bot's /feedback prompt."""
    reply = message.reply_to_message
    return (
        message.text is not None
        and reply is not None
        and reply.from_user is not None
        and reply.from_user.is_bot
        and reply.text in FEEDBACK_PROMPT_TEXTS
    )


async def handle_feedback_command(message: Message, session: AsyncSession) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    await message.answer(
        t(user.ui_lang, "feedback_prompt"), reply_markup=ForceReply(selective=True)
    )


async def handle_feedback_reply(message: Message, session: AsyncSession, bot: Bot) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    context = await build_bot_context(session, user.id)
    settings = get_settings()
    # Read before posting: a failed post can roll back and expire `user`.
    thanks = t(user.ui_lang, "feedback_thanks")

    await submit_feedback(
        session,
        bot=bot,
        feedback_chat_id=settings.feedback_chat_id,
        user=user,
        first_name=message.from_user.first_name,
        username=message.from_user.username,
        context=context,
        text=message.text,
    )

    await message.answer(thanks)


def register_feedback_handlers(router: Router) -> None:
    router.message.register(handle_feedback_command, Command("feedback"))
    router.message.register(handle_feedback_reply, is_feedback_reply)
