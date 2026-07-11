"""Exam simulation: `/exam` command, timed answer flow, and the result card
(issue #9, design §5/§6).

Unlike practice, exam mode gives **no feedback** until it ends — the edited
message on each tap just clears its keyboard (the `try_edit` idempotency
test-and-set, mirroring practice's `handle_answer`), never revealing the
correct option. All exam state lives in `ExamSession` (see
`backend.core.exam`), so resuming after a bot restart is just reading the
row back; the 60-minute limit is enforced both by a best-effort in-process
timer (lost on restart) and, authoritatively, by the on-answer / `/exam`
`is_expired` check, which reads from the DB and so survives one.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, FSInputFile, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.bot.editing import try_edit
from backend.bot.handlers.practice import TELEGRAM_CAPTION_LIMIT, format_question_text
from backend.bot.keyboards import EMPTY_KEYBOARD, exam_answer_keyboard, exam_result_keyboard
from backend.core.config import get_settings
from backend.core.content import CONTENT_DIR
from backend.core.exam import (
    EXAM_DURATION,
    EXAM_QUESTION_COUNT,
    ExamResult,
    draw_exam_questions,
    finalize_exam,
    is_expired,
    render_result_card,
)
from backend.core.models import Attempt, ExamSession, Question, User
from backend.core.randomization import generate_perm
from backend.core.users import get_or_create_user

logger = logging.getLogger(__name__)

NEEDS_ONBOARDING_TEXT = "Bitte zuerst /start abschließen."

# Keeps a strong reference to scheduled timeout tasks so they aren't
# garbage-collected mid-flight (asyncio only holds a weak one itself).
_TIMEOUT_TASKS: set[asyncio.Task] = set()


async def _get_in_progress_session(session: AsyncSession, user_id: int) -> ExamSession | None:
    result = await session.execute(
        select(ExamSession)
        .where(ExamSession.user_id == user_id, ExamSession.finished_at.is_(None))
        .order_by(ExamSession.started_at.desc())
    )
    return result.scalars().first()


def _first_unanswered_index(exam_session: ExamSession) -> int:
    for i in range(len(exam_session.question_ids)):
        if str(i) not in exam_session.answers:
            return i
    return len(exam_session.question_ids)  # fully answered but not yet finalized (race)


async def _send_exam_question(
    target: Message,
    session: AsyncSession,
    exam_session: ExamSession,
    index: int,
    ui_lang: str | None,
) -> None:
    """Render question at `index` (reusing practice's format_question_text +
    image/caption-length handling) behind an exam answer keyboard, with a
    progress line prefixed.

    Options are shuffled per presentation (issue #15), same rule as
    practice (placeholder-numbered image questions never shuffle). Exam has
    no reveal, so unlike practice's callback data the permutation itself
    doesn't need to be persisted anywhere - a resend on /exam resume is a
    fresh presentation and reshuffling there is fine.
    """
    question = await session.get(Question, exam_session.question_ids[index])
    perm = generate_perm(question.options)
    progress = f"Frage {index + 1}/{EXAM_QUESTION_COUNT}"
    text = f"{progress}\n\n{format_question_text(question, perm)}"
    keyboard = exam_answer_keyboard(exam_session.id, index, ui_lang, perm)

    if question.image_path:
        photo = FSInputFile(CONTENT_DIR / question.image_path)
        if len(text) <= TELEGRAM_CAPTION_LIMIT:
            await target.answer_photo(photo, caption=text, reply_markup=keyboard)
        else:
            await target.answer_photo(photo)
            await target.answer(text, reply_markup=keyboard)
    else:
        await target.answer(text, reply_markup=keyboard)


async def _send_result_card(
    bot: Bot, chat_id: int, result: ExamResult, ui_lang: str | None
) -> None:
    text = render_result_card(result, ui_lang, get_settings().ads_enabled)
    username = (await bot.me()).username
    keyboard = exam_result_keyboard(username, result, ui_lang)
    await bot.send_message(chat_id, text, reply_markup=keyboard)


async def _finalize_and_send_result(
    bot: Bot,
    chat_id: int,
    session: AsyncSession,
    exam_session: ExamSession,
    now: datetime,
    ui_lang: str | None,
) -> None:
    result = await finalize_exam(session, exam_session, now)
    await _send_result_card(bot, chat_id, result, ui_lang)


async def _run_exam_timeout(
    sessionmaker: async_sessionmaker[AsyncSession], exam_session_id: int, bot: Bot, chat_id: int
) -> None:
    """Best-effort: sleeps for the exam duration, then finalizes + sends the
    result card if the exam is still open. This task is lost on restart —
    the authoritative expiry check is `is_expired`, re-run from the DB on
    the next `/exam` or answer, which does survive one. Never raises: a
    failure here must not crash the app.
    """
    try:
        await asyncio.sleep(EXAM_DURATION.total_seconds())
        async with sessionmaker() as session:
            exam_session = await session.get(ExamSession, exam_session_id)
            if exam_session is None or exam_session.finished_at is not None:
                return
            user = await session.get(User, exam_session.user_id)
            await _finalize_and_send_result(
                bot,
                chat_id,
                session,
                exam_session,
                datetime.now(tz=UTC),
                user.ui_lang if user else None,
            )
    except Exception:
        logger.exception("exam timeout task failed for exam_session_id=%s", exam_session_id)


def _schedule_timeout(
    sessionmaker: async_sessionmaker[AsyncSession], exam_session_id: int, bot: Bot, chat_id: int
) -> None:
    task = asyncio.create_task(_run_exam_timeout(sessionmaker, exam_session_id, bot, chat_id))
    _TIMEOUT_TASKS.add(task)
    task.add_done_callback(_TIMEOUT_TASKS.discard)


async def handle_exam_command(
    message: Message,
    session: AsyncSession,
    sessionmaker: async_sessionmaker[AsyncSession],
    bot: Bot,
) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    if user.bundesland is None:
        await message.answer(NEEDS_ONBOARDING_TEXT)
        return

    now = datetime.now(tz=UTC)
    existing = await _get_in_progress_session(session, user.id)
    if existing is not None:
        if is_expired(existing, now) or len(existing.answers) >= EXAM_QUESTION_COUNT:
            await _finalize_and_send_result(
                bot, message.chat.id, session, existing, now, user.ui_lang
            )
        else:
            await _send_exam_question(
                message, session, existing, _first_unanswered_index(existing), user.ui_lang
            )
        return

    question_ids = await draw_exam_questions(session, user.bundesland)
    exam_session = ExamSession(
        user_id=user.id,
        bundesland=user.bundesland,
        question_ids=question_ids,
        answers={},
        started_at=now,
    )
    session.add(exam_session)
    await session.commit()
    await session.refresh(exam_session)

    _schedule_timeout(sessionmaker, exam_session.id, bot, message.chat.id)
    await _send_exam_question(message, session, exam_session, 0, user.ui_lang)


async def handle_exam_answer(callback: CallbackQuery, session: AsyncSession, bot: Bot) -> None:
    _, session_id_str, index_str, opt_str = callback.data.split(":")
    exam_session = await session.get(ExamSession, int(session_id_str))
    if exam_session is None or exam_session.finished_at is not None:
        await callback.answer()
        return

    # Ownership check: the answer/Attempt writes below are keyed off
    # exam_session.user_id (the owner), so a forged/guessed session_id from a
    # different user could otherwise write into — and even finalize —
    # someone else's exam. Reject a non-owner as a no-op, mirroring the
    # already-finished branch (still ack, record nothing, advance nothing).
    user = await get_or_create_user(session, callback.from_user.id)
    if user.id != exam_session.user_id:
        await callback.answer()
        return

    index = int(index_str)
    opt = int(opt_str)
    ui_lang = user.ui_lang

    now = datetime.now(tz=UTC)
    if is_expired(exam_session, now):
        await _finalize_and_send_result(
            bot, callback.message.chat.id, session, exam_session, now, ui_lang
        )
        await callback.answer()
        return

    # Edit-first idempotency, mirroring practice's handle_answer: clearing
    # the keyboard is the test-and-set, so a duplicate delivery neither
    # records a second Attempt nor advances twice. No reveal — the message
    # just loses its buttons, never showing the correct option.
    cleared = await try_edit(callback.message.edit_reply_markup(reply_markup=EMPTY_KEYBOARD))
    if cleared:
        question = await session.get(Question, exam_session.question_ids[index])
        answers = dict(exam_session.answers)
        answers[str(index)] = opt
        exam_session.answers = answers  # reassign (not mutate) so SQLAlchemy sees the change
        session.add(
            Attempt(
                user_id=exam_session.user_id,
                question_id=question.id,
                mode="exam",
                chosen_option=opt,
                is_correct=opt == question.correct_index,
            )
        )
        await session.commit()

        if len(exam_session.answers) >= EXAM_QUESTION_COUNT:
            await _finalize_and_send_result(
                bot, callback.message.chat.id, session, exam_session, now, ui_lang
            )
        else:
            await _send_exam_question(callback.message, session, exam_session, index + 1, ui_lang)
    await callback.answer()


def register_exam_handlers(router: Router) -> None:
    router.message.register(handle_exam_command, Command("exam"))
    router.callback_query.register(handle_exam_answer, F.data.startswith("exam:"))
