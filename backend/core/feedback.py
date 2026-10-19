"""Feedback channel (issue #12, design §5): shared logic between the bot's
`/feedback` command and the Mini App's `POST /api/feedback` route — persist
to the `feedback` table, then best-effort post a formatted summary to the
private admin group (`FEEDBACK_CHAT_ID`). The DB commit happens first, so a
posting failure (missing config, network error, bot not wired up) never
loses the feedback; the exception is logged and swallowed.
"""

from __future__ import annotations

import html
import logging
import re

from aiogram import Bot
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import Attempt, Feedback, Question, User
from backend.core.support import MAX_MESSAGE_LEN, cut_to_fit, post_in_group, tg_len, thread_user

logger = logging.getLogger(__name__)

# Design §5's exact title and separator of the admin-group post.
FEEDBACK_TITLE = "💬 Feedback"
SEPARATOR = "———"

# The header's field separator and line breaks; a name holding one could
# forge header fields, and the header is routing data (backend.core.support).
_HEADER_BREAKERS = str.maketrans({"·": " ", "\n": " ", "\r": " "})


def sanitize_name(name: str) -> str:
    """A user-supplied name with the header's separators and line breaks removed."""
    return name.translate(_HEADER_BREAKERS).strip()


async def build_bot_context(session: AsyncSession, user_id: int) -> str:
    """"question <catalog_number> (<mode>)" from the user's most recent
    Attempt, else "bot" (controller resolution #2)."""
    result = await session.execute(
        select(Attempt, Question)
        .join(Question, Question.id == Attempt.question_id)
        .where(Attempt.user_id == user_id)
        .order_by(Attempt.answered_at.desc())
        .limit(1)
    )
    row = result.first()
    if row is None:
        return "bot"
    attempt, question = row
    return f"question {question.catalog_number} ({attempt.mode})"


def format_admin_post(
    *,
    first_name: str,
    username: str | None,
    tg_user_id: int,
    ui_lang: str | None,
    bundesland: str | None,
    context: str | None,
    text: str,
    title: str = FEEDBACK_TITLE,
) -> str:
    """Exact format from design §5. Goes out under Telegram's HTML parse
    mode, and `first_name`/`username`/`context`/`text` are all user-supplied
    (or, for `context`, client-supplied), so they're HTML-escaped here. The
    text is cut (ending in "…") so the post fits one Telegram message.
    """
    who = html.escape(sanitize_name(first_name))
    if username:
        who += f" (@{html.escape(sanitize_name(username))})"
    lang = ui_lang or "-"
    land = bundesland or "-"
    context_line = html.escape(context) if context else "-"
    header = (
        f"{title}\n"
        f"From: {who} · id {tg_user_id} · lang {lang} · Bundesland {land}\n"
        f"Context: {context_line}\n"
        f"{SEPARATOR}\n"
    )
    # Telegram counts the text after HTML parsing, so measure it unescaped.
    body, _ = cut_to_fit(text, MAX_MESSAGE_LEN - tg_len(html.unescape(header)))
    return header + html.escape(body)


# The last segments of format_admin_post's From line, anchored at the line
# end, so an id typed earlier in the line (in a name) cannot match.
_HEADER_ID_RE = re.compile(
    r"·\s*id\s+(\d+)\s*·\s*lang\s+\S+\s*·\s*Bundesland\s+\S+\s*$", re.MULTILINE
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


async def post_to_admin_group(
    bot: Bot | None,
    feedback_chat_id: int | None,
    *,
    session: AsyncSession,
    first_name: str,
    username: str | None,
    tg_user_id: int,
    ui_lang: str | None,
    bundesland: str | None,
    context: str | None,
    text: str,
    title: str = FEEDBACK_TITLE,
    reply_to_message_id: int | None = None,
) -> bool:
    """Post the feedback to the admin group; returns whether it was posted."""
    if bot is None or feedback_chat_id is None:
        logger.info(
            "Feedback stored but not posted to admin group "
            "(bot instance or FEEDBACK_CHAT_ID not configured)."
        )
        return False
    message = format_admin_post(
        first_name=first_name,
        username=username,
        tg_user_id=tg_user_id,
        ui_lang=ui_lang,
        bundesland=bundesland,
        context=context,
        text=text,
        title=title,
    )
    return await post_in_group(
        bot,
        session,
        feedback_chat_id,
        message,
        tg_user_id=tg_user_id,
        reply_to_message_id=reply_to_message_id,
    )


async def submit_feedback(
    session: AsyncSession,
    *,
    bot: Bot | None,
    feedback_chat_id: int | None,
    user: User,
    first_name: str,
    username: str | None,
    context: str | None,
    text: str,
    title: str = FEEDBACK_TITLE,
    reply_to_message_id: int | None = None,
) -> Feedback:
    """Store the feedback row (committed first) then best-effort post it to
    the admin group. Shared by the bot's `/feedback` reply handler, the
    Mini App's `POST /api/feedback` route and a user's Reply to a support
    answer (which passes its own `title` and the group thread to reply to).
    """
    feedback = Feedback(user_id=user.id, text=text, context=context)
    session.add(feedback)
    await session.commit()
    # Read before posting: a failed post can roll back and expire it.
    feedback_id = feedback.id

    posted = await post_to_admin_group(
        bot,
        feedback_chat_id,
        session=session,
        first_name=first_name,
        username=username,
        tg_user_id=user.tg_user_id,
        ui_lang=user.ui_lang,
        bundesland=user.bundesland,
        context=context,
        text=text,
        title=title,
        reply_to_message_id=reply_to_message_id,
    )
    if not posted and bot is not None and feedback_chat_id is not None:
        logger.error("Feedback %s is stored but not in the admin group.", feedback_id)
    return feedback
