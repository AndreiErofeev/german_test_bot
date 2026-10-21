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
import html
import logging
from datetime import UTC, datetime

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from backend.bot.editing import try_edit
from backend.bot.handlers.practice import TELEGRAM_CAPTION_LIMIT, format_question_text
from backend.bot.keyboards import (
    EMPTY_KEYBOARD,
    exam_answer_keyboard,
    exam_framing_keyboard,
    exam_result_keyboard,
    exam_review_keyboard,
)
from backend.core.ads import EXAM_RESULT, load_enabled_ads
from backend.core.config import get_settings
from backend.core.content import CONTENT_DIR
from backend.core.exam import (
    EXAM_DURATION,
    EXAM_QUESTION_COUNT,
    ExamResult,
    ReviewQuestion,
    draw_exam_questions,
    finalize_exam,
    first_unanswered_index,
    get_in_progress_session,
    get_missed_review_questions,
    is_expired,
    needs_finalize,
    record_exam_answer,
    render_result_card,
)
from backend.core.explanations import explanation_lang, get_explanation
from backend.core.i18n import t
from backend.core.models import ExamSession, Question, User
from backend.core.randomization import generate_perm
from backend.core.users import get_or_create_user

logger = logging.getLogger(__name__)

# Keeps a strong reference to scheduled timeout tasks so they aren't
# garbage-collected mid-flight (asyncio only holds a weak one itself).
_TIMEOUT_TASKS: set[asyncio.Task] = set()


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
    progress = t(ui_lang, "exam_question_progress").format(
        index=index + 1, total=EXAM_QUESTION_COUNT
    )
    text = f"{progress}\n\n{format_question_text(question, perm)}"
    keyboard = exam_answer_keyboard(exam_session.id, index, ui_lang, perm)

    if question.image_path:
        photo = FSInputFile(CONTENT_DIR / question.image_path)
        if len(text) <= TELEGRAM_CAPTION_LIMIT:
            sent = await target.answer_photo(photo, caption=text, reply_markup=keyboard)
        else:
            await target.answer_photo(photo)
            sent = await target.answer(text, reply_markup=keyboard)
    else:
        sent = await target.answer(text, reply_markup=keyboard)
    exam_session.question_message_id = sent.message_id
    await session.commit()


async def _clear_question_buttons(bot: Bot, chat_id: int, message_id: int | None) -> None:
    """Best effort: remove an exam question message's buttons. The message
    may already have no buttons or be deleted.
    """
    if message_id is None:
        return
    try:
        await bot.edit_message_reply_markup(
            chat_id=chat_id, message_id=message_id, reply_markup=EMPTY_KEYBOARD
        )
    except TelegramBadRequest:
        pass


async def _forget_question_message_if_cleared(
    session: AsyncSession, exam_session: ExamSession, message_id: int
) -> None:
    """The buttons of `message_id` are gone: if it is the stored live copy,
    forget it, so a later clear (resume, finish) does not edit a message
    that has no buttons (Telegram rejects it with "message is not modified").
    """
    if exam_session.question_message_id == message_id:
        exam_session.question_message_id = None
        await session.commit()


async def _resend_current_question(
    target: Message,
    session: AsyncSession,
    bot: Bot,
    chat_id: int,
    exam_session: ExamSession,
    ui_lang: str | None,
) -> None:
    """Resume: send the first unanswered question again, after removing the
    buttons of the previous copy, so only one copy is live (QA 2026-10-02
    #6c).
    """
    await _clear_question_buttons(bot, chat_id, exam_session.question_message_id)
    await _send_exam_question(
        target, session, exam_session, first_unanswered_index(exam_session), ui_lang
    )


async def _send_result_card(
    bot: Bot,
    session: AsyncSession,
    chat_id: int,
    result: ExamResult,
    ui_lang: str | None,
    exam_session_id: int,
) -> None:
    settings = get_settings()
    ad = (await load_enabled_ads(session)).get(EXAM_RESULT)
    text = render_result_card(result, ui_lang, ad)
    username = (await bot.me()).username
    keyboard = exam_result_keyboard(
        username, result, ui_lang, settings.webapp_url, exam_session_id
    )
    await bot.send_message(
        chat_id,
        text,
        reply_markup=keyboard,
        # The ad link must not add a large link preview under the card.
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )


async def _finalize_and_send_result(
    bot: Bot,
    chat_id: int,
    session: AsyncSession,
    exam_session: ExamSession,
    now: datetime,
    ui_lang: str | None,
) -> None:
    """Bot-side finish (timer, expiry on a tap or /exam, last answer). The
    row lock lets only one of several racing finishers send the result card.
    The live question loses its buttons before the finish commits, so a
    later tap on it can't reach the "finished elsewhere" branch and send the
    card a second time.
    """
    await session.refresh(exam_session, with_for_update=True)
    if exam_session.finished_at is not None:
        return
    await _clear_question_buttons(bot, chat_id, exam_session.question_message_id)
    exam_session.question_message_id = None
    result = await finalize_exam(session, exam_session, now)
    await _send_result_card(bot, session, chat_id, result, ui_lang, exam_session.id)


def _format_review_question(review: ReviewQuestion) -> str:
    """The German stem + options in catalog order (never shuffled - this is
    the identity-order review, not a fresh presentation), HTML-escaped since
    this is sent under Telegram's HTML parse mode. Marks the correct option
    with ✅ and, if the user chose differently, their wrong pick with ❌; an
    unanswered (timed-out) question gets no ❌ at all.
    """
    question = review.question
    lines = [html.escape(question.text_de), ""]
    for i, opt in enumerate(question.options):
        if i == question.correct_index:
            marker = " ✅"
        elif i == review.chosen_index:
            marker = " ❌"
        else:
            marker = ""
        lines.append(f"{i + 1}. {html.escape(opt)}{marker}")
    return "\n".join(lines)


async def _send_review_question(
    target: Message,
    session: AsyncSession,
    missed: list[ReviewQuestion],
    page: int,
    exam_session_id: int,
    ui_lang: str | None,
    user: User,
) -> None:
    """Render review page `page` of `missed` as its own
    message: progress line, the question + revealed options, then the
    pre-generated explanation (issue #8) in the user's explanation language -
    same 💡/🧠 format as practice's `handle_why`. The last page carries no
    [Weiter] keyboard and ends with an encouraging line instead.
    """
    review = missed[page]
    question = review.question
    explanation = await get_explanation(session, question.id, explanation_lang(user))

    lines = [t(ui_lang, "exam_review_progress").format(index=page + 1, total=len(missed)), ""]
    lines.append(_format_review_question(review))
    if explanation is not None:
        lines.append("")
        lines.append(f"💡 {html.escape(explanation.why)}")
        lines.append("")
        lines.append(f"🧠 {html.escape(explanation.hint)}")

    is_last = page + 1 >= len(missed)
    if is_last:
        lines.append("")
        lines.append(t(ui_lang, "exam_review_done"))
        keyboard = None
    else:
        keyboard = exam_review_keyboard(exam_session_id, page + 1, ui_lang)

    text = "\n".join(lines)

    if question.image_path:
        photo = FSInputFile(CONTENT_DIR / question.image_path)
        if len(text) <= TELEGRAM_CAPTION_LIMIT:
            await target.answer_photo(photo, caption=text, reply_markup=keyboard)
        else:
            await target.answer_photo(photo)
            await target.answer(text, reply_markup=keyboard)
    else:
        await target.answer(text, reply_markup=keyboard)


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


async def _resume_or_start_exam(
    target: Message,
    session: AsyncSession,
    sessionmaker: async_sessionmaker[AsyncSession],
    bot: Bot,
    chat_id: int,
    user: User,
    now: datetime,
) -> None:
    """Shared by the confirm handler's happy path and its defensive
    re-check: resume an in-progress session if one already exists (e.g. a
    second /exam framing message tapped after the first already drew one -
    see `handle_exam_start_confirm`), otherwise draw a fresh exam.
    """
    existing = await get_in_progress_session(session, user.id)
    if existing is not None:
        if needs_finalize(existing, now):
            await _finalize_and_send_result(bot, chat_id, session, existing, now, user.ui_lang)
        else:
            await _resend_current_question(target, session, bot, chat_id, existing, user.ui_lang)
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

    _schedule_timeout(sessionmaker, exam_session.id, bot, chat_id)
    await _send_exam_question(target, session, exam_session, 0, user.ui_lang)


async def handle_exam_command(message: Message, session: AsyncSession, bot: Bot) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    if user.bundesland is None:
        await message.answer(t(user.ui_lang, "needs_onboarding"))
        return

    now = datetime.now(tz=UTC)
    existing = await get_in_progress_session(session, user.id)
    if existing is not None:
        if needs_finalize(existing, now):
            await _finalize_and_send_result(
                bot, message.chat.id, session, existing, now, user.ui_lang
            )
        else:
            await _resend_current_question(
                message, session, bot, message.chat.id, existing, user.ui_lang
            )
        return

    # No in-progress session (issue #18, UX review F2): show the pre-exam
    # framing instead of drawing immediately - the exam is only created, and
    # its 60-minute clock only starts, on the user's Start tap.
    await message.answer(
        t(user.ui_lang, "exam_framing_intro"), reply_markup=exam_framing_keyboard(user.ui_lang)
    )


async def handle_exam_start_confirm(
    callback: CallbackQuery,
    session: AsyncSession,
    sessionmaker: async_sessionmaker[AsyncSession],
    bot: Bot,
) -> None:
    """Start tapped on the framing message. Clearing its keyboard is the
    test-and-set (mirroring `handle_exam_answer`): a duplicate delivery of
    the same tap is a no-op. A second, *distinct* framing message (from a
    second /exam before either was answered) can't be caught by that alone,
    since each edits its own message independently - `_resume_or_start_exam`
    re-checks for an in-progress session first and resumes it instead of
    drawing a second one.

    Also re-checks `user.bundesland` (mirroring `handle_exam_command`): a
    Start tap on a leftover framing message after `/delete_me` would
    otherwise reach `draw_exam_questions` with no bundesland set.
    """
    user = await get_or_create_user(session, callback.from_user.id)
    cleared = await try_edit(callback.message.edit_reply_markup(reply_markup=EMPTY_KEYBOARD))
    if cleared:
        if user.bundesland is None:
            await callback.message.answer(t(user.ui_lang, "needs_onboarding"))
        else:
            now = datetime.now(tz=UTC)
            await _resume_or_start_exam(
                callback.message, session, sessionmaker, bot, callback.message.chat.id, user, now
            )
    await callback.answer()


async def handle_exam_start_cancel(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await get_or_create_user(session, callback.from_user.id)
    await try_edit(
        callback.message.edit_text(t(user.ui_lang, "exam_cancelled"), reply_markup=EMPTY_KEYBOARD)
    )
    await callback.answer()


async def handle_exam_answer(callback: CallbackQuery, session: AsyncSession, bot: Bot) -> None:
    _, session_id_str, index_str, opt_str = callback.data.split(":")
    exam_session = await session.get(ExamSession, int(session_id_str))
    if exam_session is None:
        await callback.answer()
        return

    # Ownership check: the answer/Attempt writes below are keyed off
    # exam_session.user_id (the owner), so a forged/guessed session_id from a
    # different user could otherwise write into — and even finalize —
    # someone else's exam. Reject a non-owner as a no-op (still ack, record
    # nothing, advance nothing).
    user = await get_or_create_user(session, callback.from_user.id)
    if user.id != exam_session.user_id:
        await callback.answer()
        return

    index = int(index_str)
    opt = int(opt_str)
    ui_lang = user.ui_lang

    # Finished elsewhere (e.g. in the Mini App, QA 2026-10-02 #6b): say so
    # and show the result. Clearing the keyboard is the test-and-set, so a
    # duplicate tap does not send the result twice.
    if exam_session.finished_at is not None:
        cleared = await try_edit(callback.message.edit_reply_markup(reply_markup=EMPTY_KEYBOARD))
        if cleared:
            await _forget_question_message_if_cleared(
                session, exam_session, callback.message.message_id
            )
            await callback.answer(t(ui_lang, "exam_already_finished"))
            result = await finalize_exam(session, exam_session, exam_session.finished_at)
            await _send_result_card(
                bot, session, callback.message.chat.id, result, ui_lang, exam_session.id
            )
        else:
            await callback.answer()
        return

    now = datetime.now(tz=UTC)
    if is_expired(exam_session, now):
        # The finish clears the stored live copy; a stale copy is cleared here.
        if exam_session.question_message_id != callback.message.message_id:
            await _clear_question_buttons(
                bot, callback.message.chat.id, callback.message.message_id
            )
        await _finalize_and_send_result(
            bot, callback.message.chat.id, session, exam_session, now, ui_lang
        )
        # Still stored: a concurrent finish left the buttons in place.
        if exam_session.question_message_id == callback.message.message_id:
            await _clear_question_buttons(
                bot, callback.message.chat.id, callback.message.message_id
            )
        await callback.answer()
        return

    # Edit-first idempotency, mirroring practice's handle_answer: clearing
    # the keyboard is the test-and-set, so a duplicate delivery neither
    # records a second Attempt nor advances twice. No reveal — the message
    # just loses its buttons, never showing the correct option.
    #
    # record_exam_answer (core.exam) additionally refuses an index that
    # isn't the exam's next unanswered one (issue #1/#12): a stale keyboard
    # from an older /exam message can still clear here, but can no longer
    # overwrite an answer, duplicate an Attempt, or fork the flow.
    cleared = await try_edit(callback.message.edit_reply_markup(reply_markup=EMPTY_KEYBOARD))
    if cleared:
        await _forget_question_message_if_cleared(
            session, exam_session, callback.message.message_id
        )
        outcome = await record_exam_answer(session, exam_session, index, opt)
        if outcome.accepted:
            if len(exam_session.answers) >= EXAM_QUESTION_COUNT:
                await _finalize_and_send_result(
                    bot, callback.message.chat.id, session, exam_session, now, ui_lang
                )
            else:
                # Not index + 1: the Mini App may have answered later ones.
                await _send_exam_question(
                    callback.message,
                    session,
                    exam_session,
                    first_unanswered_index(exam_session),
                    ui_lang,
                )
        else:
            # Answered elsewhere already (QA 2026-10-02 #6a).
            await callback.answer(t(ui_lang, "exam_question_stale"))
            return
    await callback.answer()


def _markup_without_review_buttons(markup: InlineKeyboardMarkup | None) -> InlineKeyboardMarkup:
    """The tapped message's keyboard minus every ``examrev:`` button (issue
    #22): on the result card this keeps the Share/Dashboard buttons alive
    instead of stripping the whole row, while a [Weiter] page - whose only
    button IS the review one - still ends up with an empty keyboard.
    Removing the tapped button is a genuine markup change either way, so
    ``try_edit``'s not-modified test-and-set keeps absorbing duplicates.
    """
    if markup is None:
        return EMPTY_KEYBOARD
    rows = [
        [b for b in row if not (b.callback_data or "").startswith("examrev:")]
        for row in markup.inline_keyboard
    ]
    return InlineKeyboardMarkup(inline_keyboard=[row for row in rows if row])


async def handle_exam_review(callback: CallbackQuery, session: AsyncSession) -> None:
    """[🔍 Fehler ansehen] on the result card, and [Weiter] on each review
    page thereafter (issue #22) - both carry `examrev:<session_id>:<page>`,
    `page` being the page this tap should reveal next. Edit-first idempotency
    (mirroring `handle_exam_answer`/`handle_next`): removing the tapped
    review button from the message's keyboard is the test-and-set, so a
    duplicate delivery neither re-sends the page nor advances twice - and
    the result card's Share/Dashboard buttons survive the tap.
    """
    _, session_id_str, page_str = callback.data.split(":")
    exam_session = await session.get(ExamSession, int(session_id_str))
    if exam_session is None or exam_session.finished_at is None:
        await callback.answer()
        return

    # Ownership check, mirroring handle_exam_answer: a forged/guessed
    # session_id from a different user must not read into someone else's
    # exam review.
    user = await get_or_create_user(session, callback.from_user.id)
    if user.id != exam_session.user_id:
        await callback.answer()
        return

    page = int(page_str)

    keyboard = _markup_without_review_buttons(callback.message.reply_markup)
    cleared = await try_edit(callback.message.edit_reply_markup(reply_markup=keyboard))
    if cleared:
        # Uncapped: every mistake is reachable, one page per tap (QA #8).
        missed = await get_missed_review_questions(session, exam_session)
        if 0 <= page < len(missed):
            await _send_review_question(
                callback.message, session, missed, page, exam_session.id, user.ui_lang, user
            )
    await callback.answer()


def register_exam_handlers(router: Router) -> None:
    router.message.register(handle_exam_command, Command("exam"))
    router.callback_query.register(handle_exam_start_confirm, F.data == "examstart:go")
    router.callback_query.register(handle_exam_start_cancel, F.data == "examstart:cancel")
    router.callback_query.register(handle_exam_answer, F.data.startswith("exam:"))
    router.callback_query.register(handle_exam_review, F.data.startswith("examrev:"))
