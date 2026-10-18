"""Practice loop: serves questions from the user's pool (300 general + their
Bundesland's 10), records attempts, and edits the question message in place
to reveal the answer (design §6).

Only one question is live at a time: ``users.practice_message_id`` holds
the newest question message, and an answer first claims it with an atomic
UPDATE. Of several taps (double tap, two options, an older question
message) exactly one records an attempt; the others get a toast. Next/Stop/
Why duplicates are absorbed via ``try_edit``: their keyboard edit doubles
as a test-and-set, so a duplicate does not send a second question.
"""

from __future__ import annotations

import html
from datetime import UTC, datetime

from aiogram import F, Router
from aiogram.types import CallbackQuery, FSInputFile, Message
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.bot.editing import try_edit
from backend.bot.keyboards import (
    EMPTY_KEYBOARD,
    answer_keyboard,
    next_keyboard,
    no_more_questions_keyboard,
    reminder_keyboard,
    why_next_keyboard,
)
from backend.core.config import get_settings
from backend.core.content import CONTENT_DIR
from backend.core.explanations import explanation_lang, get_explanation
from backend.core.i18n import t
from backend.core.marks import apply_auto_mark
from backend.core.models import Attempt, Question, QuestionTranslation, User
from backend.core.practice_selection import pick_next_question
from backend.core.question_status import LEARNED_STREAK, QuestionProgress
from backend.core.randomization import IDENTITY_PERM, generate_perm, is_placeholder_options, permute
from backend.core.reminders import mark_reminder_offered, should_offer_reminder
from backend.core.srs import load_progress, record_review
from backend.core.users import get_or_create_user

# Telegram truncates (silently rejects, per the Bot API) photo captions past
# this length; longer text goes out as a separate message instead.
TELEGRAM_CAPTION_LIMIT = 1024

# Real translation languages (issue #4b); "none"/None mean the user declined
# one at onboarding.
REAL_TRANSLATION_LANGS = {"en", "ru", "tr"}


def translations_enabled(user: User) -> bool:
    """Translations are enabled (issue #6) when the user hasn't turned the
    blockquote off AND actually picked a real translation language.
    """
    return user.show_translations and user.translation_lang in REAL_TRANSLATION_LANGS


def format_question_text(question: Question, perm: str) -> str:
    if is_placeholder_options(question.options):
        return html.escape(question.text_de)
    lines = [html.escape(question.text_de), ""]
    options = permute(question.options, perm)
    lines.extend(f"{i + 1}. {html.escape(opt)}" for i, opt in enumerate(options))
    return "\n".join(lines)


def format_question_display(
    question: Question, translation: QuestionTranslation | None, perm: str
) -> str:
    """Practice-only rendering: the German stem/options (HTML-escaped, since
    this goes out under Telegram's HTML parse mode) plus, when `translation`
    is given, an expandable `<blockquote>` with the translated stem/options
    underneath. Kept separate from `format_question_text`, which the exam
    path also uses and must stay German-only (also HTML-escaped, since it
    goes out under the same parse mode).

    ``perm`` (issue #15) is the display permutation for this presentation;
    the German options and the index-aligned translation options are
    reordered identically so the two lists still line up.
    """
    placeholder = is_placeholder_options(question.options)
    lines = [html.escape(question.text_de)]
    if not placeholder:
        lines.append("")
        options = permute(question.options, perm)
        lines.extend(f"{i + 1}. {html.escape(opt)}" for i, opt in enumerate(options))

    if translation is not None:
        block_lines = [html.escape(translation.text)]
        if not placeholder:
            block_lines.append("")
            t_options = permute(translation.options, perm)
            block_lines.extend(
                f"{i + 1}. {html.escape(opt)}" for i, opt in enumerate(t_options)
            )
        block_text = "\n".join(block_lines)
        lines.append("")
        lines.append(f"<blockquote expandable>{block_text}</blockquote>")

    return "\n".join(lines)


def format_answer_reveal(
    question: Question, chosen_index: int, perm: str, ui_lang: str | None = None
) -> str:
    """Lists options in the same order the user saw (``perm``), with a
    marker, even for placeholder ("1".."4") ones — that's the only way to
    reveal *which number* was correct. ``chosen_index`` and
    ``question.correct_index`` are both catalog indices, so scoring/marking
    stays correct regardless of display order. The never-shuffle rule for
    placeholder ("1".."4") options is enforced here too, independent of
    ``perm`` - it always renders 1->4 even if the callback somehow carried
    a non-identity permutation.

    A localized verdict line (QW2) leads the text so the outcome isn't only
    a mark buried in the option list; it's deterministic from ``question``
    and ``chosen_index`` alone.
    """
    is_correct = chosen_index == question.correct_index
    verdict = t(ui_lang, "answer_correct") if is_correct else t(ui_lang, "answer_wrong")
    if is_placeholder_options(question.options):
        perm = IDENTITY_PERM
    lines = [verdict, "", html.escape(question.text_de), ""]
    for position, digit in enumerate(perm):
        catalog_index = int(digit)
        opt = html.escape(question.options[catalog_index])
        if catalog_index == question.correct_index:
            marker = " ✅"
        elif catalog_index == chosen_index:
            marker = " ❌"
        else:
            marker = ""
        lines.append(f"{position + 1}. {opt}{marker}")
    return "\n".join(lines)


def format_circles(progress: QuestionProgress) -> str:
    """Return the progress circles as emoji, for example 🟢🟢⚪ or 🔴⚪⚪."""
    if progress.last_wrong:
        return "🔴" + "⚪" * (LEARNED_STREAK - 1)
    return "🟢" * progress.streak + "⚪" * (LEARNED_STREAK - progress.streak)


async def _offer_reminder_if_eligible(target: Message, session: AsyncSession, user: User) -> None:
    """One-tap reminder offer (issue #20, UX review F4): sent at most once
    ever, the first time a practice session ends (Stop or no-more-questions)
    while the user is opted out and has never been offered before
    (backend.core.reminders.should_offer_reminder). Reuses reminder_keyboard
    and the existing `rem:set:`/`rem:off` callbacks from /reminder (issue
    #13) verbatim, so tapping an hour just works regardless of which message
    it's attached to. Stamped at send time, not answer time, so a declined
    or ignored offer never repeats.
    """
    if not should_offer_reminder(user):
        return
    await target.answer(
        t(user.ui_lang, "reminder_offer"), reply_markup=reminder_keyboard(user.ui_lang)
    )
    await mark_reminder_offered(session, user, datetime.now(tz=UTC))


async def send_question(target: Message, session: AsyncSession, user: User) -> None:
    """Send the user's next practice question as a new message.

    `target` is only ever used via `.answer()`/`.answer_photo()`, so it can be
    a plain command `Message` or a `CallbackQuery.message` interchangeably.
    """
    question = await pick_next_question(session, user.id, user.bundesland)
    if question is None:
        await target.answer(
            t(user.ui_lang, "no_more_questions"),
            reply_markup=no_more_questions_keyboard(user.ui_lang, get_settings().webapp_url),
        )
        await _offer_reminder_if_eligible(target, session, user)
        return

    translation = None
    if translations_enabled(user):
        translation = await session.scalar(
            select(QuestionTranslation).where(
                QuestionTranslation.question_id == question.id,
                QuestionTranslation.lang == user.translation_lang,
            )
        )
    perm = generate_perm(question.options)
    text = format_question_display(question, translation, perm)
    keyboard = answer_keyboard(question.id, user.ui_lang, perm)

    if question.image_path:
        photo = FSInputFile(CONTENT_DIR / question.image_path)
        if len(text) <= TELEGRAM_CAPTION_LIMIT:
            sent = await target.answer_photo(photo, caption=text, reply_markup=keyboard)
        else:
            await target.answer_photo(photo)
            sent = await target.answer(text, reply_markup=keyboard)
    else:
        sent = await target.answer(text, reply_markup=keyboard)
    # The newest question is the only live one; older messages go stale.
    user.practice_message_id = sent.message_id
    await session.commit()


async def handle_answer(callback: CallbackQuery, session: AsyncSession) -> None:
    # Callback data is untrusted (a modified client can send anything). A
    # garbled one would raise before the ack below, leaving the client
    # spinner stuck; an out-of-range chosen_index would record an Attempt,
    # an SRS lapse and an auto-mark for an option that doesn't exist (the
    # API rejects it with a 422). Both are a silent no-op, like a missing
    # question.
    try:
        _, question_id_str, chosen_str, *rest = callback.data.split(":")
        question_id = int(question_id_str)
        chosen_index = int(chosen_str)
    except ValueError:
        await callback.answer()
        return
    if not 0 <= chosen_index <= 3:
        await callback.answer()
        return

    # The perm rides in untrusted callback data (issue #15). Two cases fall
    # back to identity: a pre-issue-15 keyboard still open across the deploy
    # carries no perm part at all (identity IS the order those users saw),
    # and a forged/garbled perm that isn't a permutation of "0123" would
    # crash the reveal below (before the callback is acked). Scoring is
    # unaffected either way - chosen_index is already a catalog index.
    perm = rest[0] if rest else IDENTITY_PERM
    if sorted(perm) != sorted(IDENTITY_PERM):
        perm = IDENTITY_PERM

    question = await session.get(Question, question_id)
    if question is None:
        await callback.answer()
        return

    user = await get_or_create_user(session, callback.from_user.id)

    # Claim the live question (QA 2026-10-02 #1, #3). The UPDATE row-locks
    # the user, so of concurrent taps exactly one matches; the rest (and taps
    # on a superseded question message) record nothing and get a toast.
    claimed = await session.execute(
        update(User)
        .where(User.id == user.id, User.practice_message_id == callback.message.message_id)
        .values(practice_message_id=None)
    )
    if claimed.rowcount == 0:
        # No live question left: the tapped one was just answered (a
        # concurrent double tap), so [Next] is on screen.
        # Re-read: the loaded `user` predates the winning tap's commit.
        live_message_id = await session.scalar(
            select(User.practice_message_id).where(User.id == user.id)
        )
        key = "question_already_answered" if live_message_id is None else "question_stale"
        await callback.answer(t(user.ui_lang, key))
        return

    is_correct = chosen_index == question.correct_index
    session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            mode="practice",
            chosen_option=chosen_index,
            is_correct=is_correct,
        )
    )
    await record_review(session, user.id, question.id, is_correct)
    await apply_auto_mark(session, user, question.id, is_correct)
    progress = await load_progress(session, user.id, question.id)

    # `perm` came from the callback data itself (issue #15), so the reveal
    # is reproducible without a DB round trip.
    reveal_text = format_answer_reveal(question, chosen_index, perm, user.ui_lang)
    reveal_text += "\n\n" + format_circles(progress)
    keyboard = why_next_keyboard(question.id, user.ui_lang)
    if callback.message.photo:
        edit = callback.message.edit_caption(caption=reveal_text, reply_markup=keyboard)
    else:
        edit = callback.message.edit_text(reveal_text, reply_markup=keyboard)

    # Commit only after the edit: if Telegram rejects it, the answer rolls
    # back and the question stays live for a retap.
    await try_edit(edit)
    await session.commit()
    await callback.answer()


async def handle_why(callback: CallbackQuery, session: AsyncSession) -> None:
    question_id = int(callback.data.split(":", 1)[1])
    user = await get_or_create_user(session, callback.from_user.id)
    lang = explanation_lang(user)
    explanation = await get_explanation(session, question_id, lang)
    if explanation is None:
        await callback.answer()
        return

    # Same test-and-set idea as handle_next: swap the keyboard from
    # [Why][Next] to [Next] first; only the tap that actually changes it
    # (i.e. the first one) goes on to send the explanation.
    keyboard = next_keyboard(user.ui_lang)
    served = await try_edit(callback.message.edit_reply_markup(reply_markup=keyboard))
    if served:
        text = f"💡 {html.escape(explanation.why)}\n\n🧠 {html.escape(explanation.hint)}"
        await callback.message.answer(text)
    await callback.answer()


async def handle_next(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await get_or_create_user(session, callback.from_user.id)
    cleared = await try_edit(callback.message.edit_reply_markup(reply_markup=EMPTY_KEYBOARD))
    if cleared:  # duplicate taps must not serve a second question
        await send_question(callback.message, session, user)
    await callback.answer()


async def handle_stop(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await get_or_create_user(session, callback.from_user.id)
    cleared = await try_edit(callback.message.edit_reply_markup(reply_markup=EMPTY_KEYBOARD))
    if cleared:  # duplicate taps must not repeat the reminder offer
        await _offer_reminder_if_eligible(callback.message, session, user)
    await callback.answer(t(user.ui_lang, "stopped") if cleared else None)


def register_practice_handlers(router: Router) -> None:
    router.callback_query.register(handle_answer, F.data.startswith("ans:"))
    router.callback_query.register(handle_why, F.data.startswith("why:"))
    router.callback_query.register(handle_next, F.data == "next")
    router.callback_query.register(handle_stop, F.data == "stop")
