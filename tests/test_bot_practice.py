"""Practice loop: answer flow (correct/wrong/image), attempt recording,
[➡️ Weiter] / [⏹ Stop]. Handler tests use the same fake Bot API transport as
tests/test_bot_start.py; a couple of send_question cases are exercised
directly against a minimal fake target to isolate the caption/text-fallback
formatting logic.
"""

import asyncio
from datetime import UTC, datetime, time, timedelta
from types import SimpleNamespace

import pytest
from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageCaption,
    EditMessageReplyMarkup,
    EditMessageText,
    SendMessage,
)
from sqlalchemy import select

from backend.bot.handlers.practice import (
    format_answer_reveal,
    format_circles,
    format_question_text,
    send_question,
)
from backend.bot.setup import build_dispatcher
from backend.core.config import get_settings
from backend.core.i18n import t
from backend.core.models import (
    Attempt,
    Explanation,
    Question,
    QuestionMark,
    QuestionTranslation,
    SrsState,
    User,
)
from backend.core.question_status import LEARNED_STREAK, question_progress
from backend.core.reminders import REMINDER_HOUR_CHOICES
from tests.telegram_fakes import callback_update, make_bot, message_update


@pytest.fixture
def webapp_url(monkeypatch):
    monkeypatch.setenv("WEBAPP_URL", "https://example.com/miniapp")
    get_settings.cache_clear()
    yield "https://example.com/miniapp"
    get_settings.cache_clear()


@pytest.fixture
def no_webapp_url(monkeypatch):
    monkeypatch.setenv("WEBAPP_URL", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


async def _seed_question(db_session, **overrides) -> Question:
    defaults = dict(
        catalog_number=1,
        scope="general",
        text_de="Welche Farben hat die deutsche Flagge?",
        options=["Schwarz-Rot-Gold", "Blau-Weiß", "Grün-Weiß-Rot", "Schwarz-Rot-Grün"],
        correct_index=0,
        topic=None,
        image_path=None,
        image_credit=None,
        catalog_version="2025-05-07",
    )
    defaults.update(overrides)
    question = Question(**defaults)
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    return question


async def _seed_user(db_session, **overrides) -> User:
    # practice_message_id=10: the message most tests tap is the live question.
    defaults = dict(
        tg_user_id=42,
        ui_lang="de",
        translation_lang="none",
        bundesland="BY",
        practice_message_id=10,
    )
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _seed_explanation(db_session, question: Question, **overrides) -> Explanation:
    defaults = dict(
        question_id=question.id,
        lang="de",
        why="Weil Schwarz-Rot-Gold die Farben der deutschen Flagge sind.",
        hint="Schwarz-Rot-Gold: von unten nach oben wie die Flagge.",
    )
    defaults.update(overrides)
    explanation = Explanation(**defaults)
    db_session.add(explanation)
    await db_session.commit()
    await db_session.refresh(explanation)
    return explanation


async def _seed_translation(db_session, question: Question, **overrides) -> QuestionTranslation:
    defaults = dict(
        question_id=question.id,
        lang="ru",
        text="Какие цвета у немецкого флага?",
        options=[
            "Черно-красно-золотой",
            "Сине-белый",
            "Зелено-бело-красный",
            "Черно-красно-зеленый",
        ],
    )
    defaults.update(overrides)
    translation = QuestionTranslation(**defaults)
    db_session.add(translation)
    await db_session.commit()
    await db_session.refresh(translation)
    return translation


# --- answer flow (via the real dispatcher) -----------------------------------


async def test_correct_answer_marks_choice_and_records_attempt(db_session, db_sessionmaker):
    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert len(edits) == 1
    assert "Schwarz-Rot-Gold ✅" in edits[0].text
    assert edits[0].reply_markup.inline_keyboard[0][1].callback_data == "next"

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].is_correct is True
    assert attempts[0].chosen_option == 0
    assert attempts[0].mode == "practice"
    await bot.session.close()


async def test_answer_updates_the_srs_state_for_that_question(db_session, db_sessionmaker):
    # The bot's answer must feed the scheduler, not only log an Attempt:
    # pick_next_question reads srs_state, and the Mini App writes the same
    # row (tests/test_practice_api.py). First correct answer -> streak 1,
    # due at the start of the next Berlin day.
    question = await _seed_question(db_session)
    user = await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )

    state = (await db_session.execute(select(SrsState))).scalar_one()
    assert (state.user_id, state.question_id) == (user.id, question.id)
    assert state.reps == 1
    assert state.interval_days == 1
    await bot.session.close()


async def test_wrong_answer_marks_both_chosen_and_correct_option(db_session, db_sessionmaker):
    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:1:0123", text="..."
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert "Schwarz-Rot-Gold ✅" in edits[0].text
    assert "Blau-Weiß ❌" in edits[0].text

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts[0].is_correct is False
    assert attempts[0].chosen_option == 1
    await bot.session.close()


async def test_image_question_answer_edits_caption_not_text(db_session, db_sessionmaker):
    question = await _seed_question(db_session, image_path="images/general_021.png")
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"ans:{question.id}:0:0123",
            photo=True,
            caption="...",
        ),
    )

    assert not any(isinstance(c, EditMessageText) for c in bot.session.calls)
    captions = [c for c in bot.session.calls if isinstance(c, EditMessageCaption)]
    assert len(captions) == 1
    assert "Schwarz-Rot-Gold ✅" in captions[0].caption
    await bot.session.close()


async def test_answer_reveal_marks_correct_number_for_placeholder_options(
    db_session, db_sessionmaker
):
    # Composite-picture questions store options=["1","2","3","4"] — the four
    # choices live in the image itself (content/README.md).
    question = await _seed_question(
        db_session,
        image_path="images/general_021.png",
        options=["1", "2", "3", "4"],
        correct_index=2,
    )
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"ans:{question.id}:0:0123",
            photo=True,
            caption="...",
        ),
    )

    captions = [c for c in bot.session.calls if isinstance(c, EditMessageCaption)]
    assert "3. 3 ✅" in captions[0].caption
    assert "1. 1 ❌" in captions[0].caption
    await bot.session.close()


async def test_next_button_clears_old_keyboard_and_sends_new_question(db_session, db_sessionmaker):
    question = await _seed_question(db_session, catalog_number=1)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="next"))

    markup_clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert len(markup_clears) == 1
    assert markup_clears[0].reply_markup.inline_keyboard == []

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert question.text_de in sent[0].text
    await bot.session.close()


async def test_stop_button_clears_keyboard_without_recording_an_attempt(
    db_session, db_sessionmaker
):
    await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="stop"))

    markup_clears = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert len(markup_clears) == 1
    assert markup_clears[0].reply_markup.inline_keyboard == []

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []
    await bot.session.close()


async def test_practice_chrome_buttons_follow_the_users_ui_language(db_session, db_sessionmaker):
    # Only the Stop/Next button chrome is localized; question content itself
    # stays German-only (translations are issue #6).
    question = await _seed_question(db_session)
    await _seed_user(db_session, ui_lang="ru")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="next"))
    await dp.feed_update(
        bot,
        callback_update(
            update_id=2, chat_id=42, message_id=100, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    stop_row = sent[0].reply_markup.inline_keyboard[1]
    assert stop_row[0].text == t("ru", "stop")
    assert "Welche Farben" in sent[0].text  # the question itself stays German

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[0].reply_markup.inline_keyboard[0][1].text == t("ru", "next")
    await bot.session.close()


# --- auto-mark / auto-unmark (issue #32) --------------------------------------


async def _marks_for(db_session, user_id: int) -> list[QuestionMark]:
    result = await db_session.execute(select(QuestionMark).where(QuestionMark.user_id == user_id))
    return result.scalars().all()


async def test_bot_wrong_answer_marks_when_auto_mark_wrong_is_on(db_session, db_sessionmaker):
    question = await _seed_question(db_session)  # correct_index=0
    user = await _seed_user(db_session, auto_mark_wrong=True)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:1:0123", text="..."
        ),
    )

    marks = await _marks_for(db_session, user.id)
    assert len(marks) == 1
    assert marks[0].question_id == question.id
    await bot.session.close()


async def test_bot_wrong_answer_does_not_mark_when_auto_mark_wrong_is_off(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, auto_mark_wrong=False)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:1:0123", text="..."
        ),
    )

    assert await _marks_for(db_session, user.id) == []
    await bot.session.close()


async def _seed_marked_streak(db_session, user, question, reps: int) -> None:
    """Mark the question and give it a streak last stepped two days ago, so a correct
    answer now adds one step."""
    two_days_ago = datetime.now(tz=UTC) - timedelta(days=2)
    db_session.add(QuestionMark(user_id=user.id, question_id=question.id))
    db_session.add(
        SrsState(
            user_id=user.id,
            question_id=question.id,
            reps=reps,
            interval_days=1,
            due_at=two_days_ago,
            last_reviewed_at=two_days_ago,
        )
    )
    await db_session.commit()


async def _answer_correctly(db_sessionmaker, question) -> None:
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    await bot.session.close()


async def test_bot_correct_answer_unsaves_the_question_it_makes_learned_when_setting_is_on(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)  # correct_index=0
    user = await _seed_user(db_session, auto_unmark_learned=True)
    await _seed_marked_streak(db_session, user, question, reps=LEARNED_STREAK - 1)

    await _answer_correctly(db_sessionmaker, question)

    assert await _marks_for(db_session, user.id) == []


async def test_bot_correct_answer_keeps_the_question_it_makes_learned_when_setting_is_off(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, auto_unmark_learned=False)
    await _seed_marked_streak(db_session, user, question, reps=LEARNED_STREAK - 1)

    await _answer_correctly(db_sessionmaker, question)

    marks = await _marks_for(db_session, user.id)
    assert [mark.question_id for mark in marks] == [question.id]


async def test_bot_correct_answer_keeps_a_question_that_is_not_learned_yet(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, auto_unmark_learned=True)
    await _seed_marked_streak(db_session, user, question, reps=0)

    await _answer_correctly(db_sessionmaker, question)

    assert len(await _marks_for(db_session, user.id)) == 1


# --- reveal verdict line (issue #19, QW2) -------------------------------------


def test_format_answer_reveal_leads_with_localized_correct_verdict():
    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Q?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    text = format_answer_reveal(question, chosen_index=0, perm="0123", ui_lang="ru")
    assert text.startswith(t("ru", "answer_correct"))


def test_format_answer_reveal_leads_with_localized_wrong_verdict():
    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Q?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    text = format_answer_reveal(question, chosen_index=1, perm="0123", ui_lang="tr")
    assert text.startswith(t("tr", "answer_wrong"))


def test_format_question_text_escapes_html_special_characters():
    # The exam path (backend/bot/handlers/exam.py) sends this straight into
    # Telegram's HTML parse mode, so stem/options must never carry raw
    # HTML-significant characters through from content.
    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Recht & Ordnung <Test>",
        options=["A & B", "<script>", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    text = format_question_text(question, perm="0123")
    assert "&amp;" in text
    assert "&lt;script&gt;" in text
    assert "Recht & Ordnung <Test>" not in text
    assert "<script>" not in text


def test_format_answer_reveal_escapes_html_special_characters():
    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Recht & Ordnung <Test>",
        options=["A & B", "<script>", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    text = format_answer_reveal(question, chosen_index=1, perm="0123", ui_lang="de")
    assert "&amp;" in text
    assert "&lt;script&gt;" in text
    assert "Recht & Ordnung <Test>" not in text
    assert "<script>" not in text


async def test_correct_answer_reveal_carries_the_localized_verdict_line(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    await _seed_user(db_session, ui_lang="ru")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[0].text.startswith(t("ru", "answer_correct"))
    await bot.session.close()


async def test_wrong_answer_reveal_carries_the_localized_verdict_line(db_session, db_sessionmaker):
    question = await _seed_question(db_session)
    await _seed_user(db_session, ui_lang="tr")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:1:0123", text="..."
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[0].text.startswith(t("tr", "answer_wrong"))
    await bot.session.close()


async def test_duplicate_answer_callback_edits_the_verdict_only_once(
    db_session, db_sessionmaker
):
    # The first delivery claims the live question; the duplicate finds it
    # already claimed, so it makes no edit at all (no "message is not
    # modified" call to Telegram - QA 2026-10-02 #14) and no second Attempt.
    question = await _seed_question(db_session)
    await _seed_user(db_session, ui_lang="ru")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    tap = dict(chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="...")

    await dp.feed_update(bot, callback_update(update_id=1, **tap))
    await dp.feed_update(bot, callback_update(update_id=2, **tap))

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert len(edits) == 1
    assert edits[0].text.startswith(t("ru", "answer_correct"))
    await bot.session.close()


# --- no-more-questions dead-end (issue #19, F5) -------------------------------


async def test_send_question_with_no_questions_left_sends_localized_cta(
    db_session, no_webapp_url
):
    # Opted into reminders already (issue #20's offer would otherwise append
    # a second message here - see the dedicated offer tests below).
    user = await _seed_user(db_session, ui_lang="ru", reminder_time=time(8, 0))
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert target.calls == [("text", t("ru", "no_more_questions"), None)]


async def test_send_question_with_no_questions_left_has_dashboard_button_when_webapp_url_set(
    db_session, webapp_url
):
    user = await _seed_user(db_session, ui_lang="en", reminder_time=time(8, 0))
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert target.calls[0][1] == t("en", "no_more_questions")
    keyboard = target.calls[0][2]
    button = keyboard.inline_keyboard[0][0]
    assert button.text == t("en", "open_dashboard")
    assert button.web_app.url == webapp_url


async def test_send_question_does_not_serve_a_question_with_3_practice_answers_today(
    db_session, no_webapp_url
):
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, ui_lang="ru", reminder_time=time(8, 0))
    for _ in range(3):
        db_session.add(
            Attempt(
                user_id=user.id,
                question_id=question.id,
                mode="practice",
                chosen_option=0,
                is_correct=True,
            )
        )
    await db_session.commit()
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert target.calls == [("text", t("ru", "no_more_questions"), None)]


# --- one-tap reminder offer (issue #20, UX review F4) -------------------------
# Both practice end states (Stop, no-more-questions) offer the reminder at
# most once ever, gated on backend.core.reminders.should_offer_reminder.


async def test_send_question_no_more_appends_reminder_offer_when_eligible(
    db_session, no_webapp_url
):
    user = await _seed_user(db_session, ui_lang="ru", reminder_time=None)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert len(target.calls) == 2
    assert target.calls[0] == ("text", t("ru", "no_more_questions"), None)
    offer_text, offer_keyboard = target.calls[1][1], target.calls[1][2]
    assert offer_text == t("ru", "reminder_offer")
    hour_buttons = [
        b
        for row in offer_keyboard.inline_keyboard
        for b in row
        if b.callback_data.startswith("rem:set:")
    ]
    assert [b.callback_data for b in hour_buttons] == [
        f"rem:set:{hour}" for hour in REMINDER_HOUR_CHOICES
    ]

    await db_session.refresh(user)
    assert user.reminder_offered_at is not None


async def test_send_question_no_more_skips_offer_when_already_opted_in(
    db_session, no_webapp_url
):
    user = await _seed_user(db_session, ui_lang="ru", reminder_time=time(8, 0))
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert len(target.calls) == 1


async def test_send_question_no_more_skips_offer_when_already_offered_before(
    db_session, no_webapp_url
):
    already_offered = datetime(2026, 7, 1, tzinfo=UTC)
    user = await _seed_user(
        db_session, ui_lang="ru", reminder_time=None, reminder_offered_at=already_offered
    )
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert len(target.calls) == 1
    await db_session.refresh(user)
    assert user.reminder_offered_at == already_offered  # unchanged, not re-stamped


async def test_stop_button_offers_reminder_when_eligible(db_session, db_sessionmaker):
    user = await _seed_user(db_session, reminder_time=None)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="stop"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t(user.ui_lang, "reminder_offer")
    hour_buttons = [
        b
        for row in sent[0].reply_markup.inline_keyboard
        for b in row
        if b.callback_data.startswith("rem:set:")
    ]
    assert [b.callback_data for b in hour_buttons] == [
        f"rem:set:{hour}" for hour in REMINDER_HOUR_CHOICES
    ]
    off_buttons = [
        b
        for row in sent[0].reply_markup.inline_keyboard
        for b in row
        if b.callback_data == "rem:off"
    ]
    assert len(off_buttons) == 1

    await db_session.refresh(user)
    assert user.reminder_offered_at is not None
    await bot.session.close()


async def test_stop_button_does_not_offer_reminder_when_already_opted_in(
    db_session, db_sessionmaker
):
    await _seed_user(db_session, reminder_time=time(20, 0))
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="stop"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent == []
    await bot.session.close()


async def test_stop_button_does_not_reoffer_reminder_once_already_offered(
    db_session, db_sessionmaker
):
    already_offered = datetime(2026, 7, 1, tzinfo=UTC)
    await _seed_user(db_session, reminder_time=None, reminder_offered_at=already_offered)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="stop"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent == []
    await bot.session.close()


async def test_duplicate_stop_callback_offers_reminder_only_once(db_session, db_sessionmaker):
    await _seed_user(db_session, reminder_time=None)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="stop"))
    await dp.feed_update(bot, callback_update(update_id=2, chat_id=42, message_id=10, data="stop"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    await bot.session.close()


async def test_tapping_an_hour_from_the_stop_offer_sets_the_reminder(db_session, db_sessionmaker):
    # The offer reuses the existing rem:set:/rem:off callbacks verbatim - the
    # handler doesn't care that the message it's editing came from Stop
    # rather than /reminder.
    user = await _seed_user(db_session, reminder_time=None)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="stop"))
    await dp.feed_update(
        bot,
        callback_update(
            update_id=2,
            chat_id=42,
            message_id=11,
            data="rem:set:20",
            text=t(user.ui_lang, "reminder_offer"),
        ),
    )

    await db_session.refresh(user)
    assert user.reminder_time == time(20, 0)
    await bot.session.close()


# --- per-presentation option shuffle (issue #15) ------------------------------
# The permutation rides along in the callback data ("ans:{qid}:{catalog_idx}:
# {perm}"), so these craft it directly rather than going through send_question -
# proving the reveal/scoring is reproducible from the callback alone, in the
# order the user actually saw, regardless of display position.


async def test_answer_scores_by_catalog_index_when_correct_option_is_shuffled(
    db_session, db_sessionmaker
):
    # correct_index=0 (Schwarz-Rot-Gold); perm "3210" displays catalog index 0
    # at position 4 (last), not position 1 - the user taps the button showing
    # it there, which carries the catalog index (0), not the display position.
    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"ans:{question.id}:0:3210",
            text="...",
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    text = edits[0].text
    assert "1. Schwarz-Rot-Grün" in text  # options[3], now shown first
    assert "4. Schwarz-Rot-Gold ✅" in text  # options[0], the correct one, now shown last

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].is_correct is True
    assert attempts[0].chosen_option == 0
    await bot.session.close()


async def test_wrong_answer_reveal_marks_the_shuffled_display_position_not_the_catalog_one(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)  # correct_index=0
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    # perm "3210": position 3 shows catalog index 1 (Blau-Weiß); user taps it.
    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"ans:{question.id}:1:3210",
            text="...",
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    text = edits[0].text
    assert "3. Blau-Weiß ❌" in text
    assert "4. Schwarz-Rot-Gold ✅" in text

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts[0].is_correct is False
    assert attempts[0].chosen_option == 1
    await bot.session.close()


async def test_placeholder_options_reveal_ignores_the_perm_in_callback_data(
    db_session, db_sessionmaker
):
    # Composite-picture questions must never shuffle even if a (forged or
    # stale) callback somehow carried a non-identity perm - the numbers are
    # paired to the image, not to the callback data.
    question = await _seed_question(
        db_session,
        image_path="images/general_021.png",
        options=["1", "2", "3", "4"],
        correct_index=2,
    )
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"ans:{question.id}:0:3210",
            photo=True,
            caption="...",
        ),
    )

    captions = [c for c in bot.session.calls if isinstance(c, EditMessageCaption)]
    # rendered from question.options directly, in catalog order - unaffected
    # by whatever perm the callback carried
    assert "3. 3 ✅" in captions[0].caption
    assert "1. 1 ❌" in captions[0].caption
    await bot.session.close()


async def test_duplicate_answer_callback_with_a_shuffled_perm_records_one_attempt(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    tap = dict(chat_id=42, message_id=10, data=f"ans:{question.id}:0:3210", text="...")

    await dp.feed_update(bot, callback_update(update_id=1, **tap))
    await dp.feed_update(bot, callback_update(update_id=2, **tap))

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2
    await bot.session.close()


@pytest.mark.parametrize("bad_perm", ["9999", "abcd", "0122", "012", ""])
async def test_structurally_invalid_perm_falls_back_to_identity_instead_of_crashing(
    db_session, db_sessionmaker, bad_perm
):
    # The perm arrives in untrusted callback data - out-of-range digits
    # ("9999"), non-digits ("abcd"), duplicates ("0122"), or a wrong length
    # must not raise (an unhandled IndexError/ValueError would fire before
    # callback.answer(), leaving the client spinner stuck). The reveal falls
    # back to identity order and the answer still scores by catalog index.
    question = await _seed_question(db_session)  # ordinary, non-placeholder options
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"ans:{question.id}:0:{bad_perm}",
            text="...",
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert len(edits) == 1
    assert "1. Schwarz-Rot-Gold ✅" in edits[0].text  # identity order
    # all four options present exactly once (a duplicate-digit or too-short
    # perm would otherwise drop/repeat options without crashing)
    assert "4. Schwarz-Rot-Grün" in edits[0].text
    assert edits[0].text.count("Grün-Weiß-Rot") == 1

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].is_correct is True

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 1
    await bot.session.close()


async def test_legacy_three_part_callback_without_perm_is_treated_as_identity(
    db_session, db_sessionmaker
):
    # Keyboards sent before issue #15 deployed carry "ans:{qid}:{idx}" with
    # no perm part, and stay tappable across a redeploy. For those, identity
    # IS the order the user saw, so the reveal must render it and the tap
    # must still record an attempt (not raise on unpack).
    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:1", text="..."
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert len(edits) == 1
    assert "1. Schwarz-Rot-Gold ✅" in edits[0].text
    assert "2. Blau-Weiß ❌" in edits[0].text

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].is_correct is False
    assert attempts[0].chosen_option == 1

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 1
    await bot.session.close()


@pytest.mark.parametrize("bad_index", ["9", "4", "-1", "x", ""])
async def test_forged_chosen_index_is_acked_without_recording_anything(
    db_session, db_sessionmaker, bad_index
):
    # chosen_index also rides in untrusted callback data. Out of range it
    # would record an Attempt, an SRS lapse and an auto-mark for an option
    # that doesn't exist (the API rejects the same input with a 422);
    # non-numeric it would raise before callback.answer(), leaving the
    # client spinner stuck. Either way: ack, edit nothing, record nothing.
    question = await _seed_question(db_session)
    await _seed_user(db_session)  # auto_mark_wrong defaults on
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=42,
            message_id=10,
            data=f"ans:{question.id}:{bad_index}:0123",
            text="...",
        ),
    )

    assert not [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert (await db_session.execute(select(Attempt))).scalars().all() == []
    assert (await db_session.execute(select(SrsState))).scalars().all() == []
    assert (await db_session.execute(select(QuestionMark))).scalars().all() == []

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 1
    await bot.session.close()


async def test_send_question_shuffles_options_and_carries_the_perm_in_the_keyboard(
    db_session, monkeypatch
):
    question = await _seed_question(db_session)
    user = await _seed_user(db_session)
    monkeypatch.setattr("backend.bot.handlers.practice.generate_perm", lambda options: "3210")
    target = _FakeTarget()

    await send_question(target, db_session, user)

    text = target.calls[0][1]
    keyboard = target.calls[0][2]
    assert "1. Schwarz-Rot-Grün" in text
    assert "2. Grün-Weiß-Rot" in text
    assert "3. Blau-Weiß" in text
    assert "4. Schwarz-Rot-Gold" in text

    buttons = keyboard.inline_keyboard[0]
    assert [b.callback_data for b in buttons] == [
        f"ans:{question.id}:3:3210",
        f"ans:{question.id}:2:3210",
        f"ans:{question.id}:1:3210",
        f"ans:{question.id}:0:3210",
    ]


async def test_send_question_shuffle_permutes_the_translation_blockquote_identically(
    db_session, monkeypatch
):
    question = await _seed_question(db_session)
    await _seed_translation(db_session, question)
    user = await _seed_user(db_session, translation_lang="ru", show_translations=True)
    monkeypatch.setattr("backend.bot.handlers.practice.generate_perm", lambda options: "3210")
    target = _FakeTarget()

    await send_question(target, db_session, user)

    text = target.calls[0][1]
    # German position 1 is options[3]; the translation is index-aligned, so
    # its position 1 must be translation.options[3] too.
    assert "1. Schwarz-Rot-Grün" in text
    assert "1. Черно-красно-зеленый" in text
    assert "4. Schwarz-Rot-Gold" in text
    assert "4. Черно-красно-золотой" in text


async def test_send_question_never_shuffles_a_placeholder_image_question(db_session):
    # Real (unseeded) randomness across many presentations - the display
    # order and every button's callback data must stay identity every time.
    question = await _seed_question(
        db_session, image_path="images/general_021.png", options=["1", "2", "3", "4"]
    )
    user = await _seed_user(db_session)

    for _ in range(20):
        target = _FakeTarget()
        await send_question(target, db_session, user)
        keyboard = target.calls[0][2]
        buttons = keyboard.inline_keyboard[0]
        assert [b.callback_data for b in buttons] == [
            f"ans:{question.id}:0:0123",
            f"ans:{question.id}:1:0123",
            f"ans:{question.id}:2:0123",
            f"ans:{question.id}:3:0123",
        ]


# --- idempotency: double-tap / duplicate callback delivery -------------------
# Telegram can deliver the same callback twice (double-tap before the edit
# lands, or redelivery after a timeout). The fake session raises "message is
# not modified" on true no-op edits, exactly like the real Bot API.


async def test_duplicate_answer_callback_records_one_attempt_and_answers_both(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    tap = dict(chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="...")

    await dp.feed_update(bot, callback_update(update_id=1, **tap))
    await dp.feed_update(bot, callback_update(update_id=2, **tap))

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1

    # both taps got their callback answered — no stuck spinner client-side
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2
    await bot.session.close()


async def test_duplicate_next_callback_does_not_send_a_second_question(
    db_session, db_sessionmaker
):
    await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="next"))
    await dp.feed_update(bot, callback_update(update_id=2, chat_id=42, message_id=10, data="next"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2
    await bot.session.close()


async def test_duplicate_stop_callback_is_answered_without_error(db_session, db_sessionmaker):
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="stop"))
    await dp.feed_update(bot, callback_update(update_id=2, chat_id=42, message_id=10, data="stop"))

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2
    await bot.session.close()


# --- Why button: pre-generated explanation, no LLM call (issue #8) -----------
# `handle_why` only ever reads the `explanations` table seeded by issue 4b's
# content pipeline; asserting the served text equals the seeded DB row (rather
# than any computed/generated text) is the evidence there's no LLM in this path.


async def test_answer_reveal_keyboard_has_why_and_next_buttons(db_session, db_sessionmaker):
    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    row = edits[0].reply_markup.inline_keyboard[0]
    assert len(row) == 2
    assert row[0].callback_data == f"why:{question.id}"
    assert row[1].callback_data == "next"
    await bot.session.close()


async def test_wrong_answer_reveal_keyboard_also_has_why_button(db_session, db_sessionmaker):
    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:1:0123", text="..."
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    row = edits[0].reply_markup.inline_keyboard[0]
    assert row[0].callback_data == f"why:{question.id}"
    assert row[1].callback_data == "next"
    await bot.session.close()


async def test_why_button_after_correct_answer_sends_explanation_from_db(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    explanation = await _seed_explanation(db_session, question, lang="de")
    await _seed_user(db_session, ui_lang="de", translation_lang="none")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data=f"why:{question.id}")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert explanation.why in sent[0].text
    assert explanation.hint in sent[0].text
    await bot.session.close()


async def test_why_button_after_wrong_answer_sends_explanation_from_db(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    explanation = await _seed_explanation(db_session, question, lang="de")
    await _seed_user(db_session, ui_lang="de", translation_lang="none")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:1:0123", text="..."
        ),
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data=f"why:{question.id}")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert explanation.why in sent[0].text
    assert explanation.hint in sent[0].text
    await bot.session.close()


async def test_why_uses_translation_lang_when_it_is_a_real_language(db_session, db_sessionmaker):
    question = await _seed_question(db_session)
    ru_explanation = await _seed_explanation(
        db_session, question, lang="ru", why="ru why text", hint="ru hint text"
    )
    await _seed_explanation(db_session, question, lang="de", why="de why text", hint="de hint text")
    await _seed_user(db_session, ui_lang="de", translation_lang="ru")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data=f"why:{question.id}")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert ru_explanation.why in sent[0].text
    await bot.session.close()


async def test_why_falls_back_to_ui_lang_when_translation_lang_is_the_string_none(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    en_explanation = await _seed_explanation(
        db_session, question, lang="en", why="en why text", hint="en hint text"
    )
    await _seed_user(db_session, ui_lang="en", translation_lang="none")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data=f"why:{question.id}")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert en_explanation.why in sent[0].text
    await bot.session.close()


async def test_why_falls_back_to_ui_lang_when_translation_lang_is_null(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    en_explanation = await _seed_explanation(
        db_session, question, lang="en", why="en why text 2", hint="en hint text 2"
    )
    await _seed_user(db_session, ui_lang="en", translation_lang=None)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data=f"why:{question.id}")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert en_explanation.why in sent[0].text
    await bot.session.close()


async def test_duplicate_why_callback_sends_only_one_explanation_message(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    await _seed_explanation(db_session, question, lang="de")
    await _seed_user(db_session, ui_lang="de", translation_lang="none")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    tap = dict(chat_id=42, message_id=10, data=f"why:{question.id}")

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    await dp.feed_update(bot, callback_update(update_id=2, **tap))
    await dp.feed_update(bot, callback_update(update_id=3, **tap))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1

    # all three taps (answer + two why taps) got acked — no stuck spinner
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 3
    await bot.session.close()


async def test_after_why_keyboard_is_just_next_and_next_still_works(db_session, db_sessionmaker):
    question = await _seed_question(db_session)
    await _seed_explanation(db_session, question, lang="de")
    # Opted into reminders already (issue #20's offer would otherwise append
    # a third message once Next hits the empty pool below).
    await _seed_user(db_session, ui_lang="de", translation_lang="none", reminder_time=time(8, 0))
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data=f"why:{question.id}")
    )

    markup_edits = [c for c in bot.session.calls if isinstance(c, EditMessageReplyMarkup)]
    assert len(markup_edits) == 1
    keyboard = markup_edits[0].reply_markup.inline_keyboard
    assert len(keyboard[0]) == 1
    assert keyboard[0][0].callback_data == "next"

    await dp.feed_update(
        bot, callback_update(update_id=3, chat_id=42, message_id=10, data="next")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 2  # the explanation message, then the new question from Next
    await bot.session.close()


async def test_why_button_missing_explanation_row_is_answered_without_crashing(
    db_session, db_sessionmaker
):
    # Defensive path only; every (question, lang) should exist in practice.
    question = await _seed_question(db_session)
    await _seed_user(db_session, ui_lang="de", translation_lang="none")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data=f"why:{question.id}")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent == []

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2
    await bot.session.close()


async def test_why_message_escapes_html_special_characters(db_session, db_sessionmaker):
    question = await _seed_question(db_session)
    await _seed_explanation(db_session, question, lang="de", why="A & B < C?", hint="<tag> & stuff")
    await _seed_user(db_session, ui_lang="de", translation_lang="none")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data=f"why:{question.id}")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert "A &amp; B &lt; C?" in sent[0].text
    assert "&lt;tag&gt; &amp; stuff" in sent[0].text
    await bot.session.close()


# --- send_question formatting (direct, no dispatcher needed) -----------------


class _FakeTarget:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def answer(self, text, reply_markup=None):
        self.calls.append(("text", text, reply_markup))
        return SimpleNamespace(message_id=len(self.calls))

    async def answer_photo(self, photo, caption=None, reply_markup=None):
        self.calls.append(("photo", caption, reply_markup))
        return SimpleNamespace(message_id=len(self.calls))


async def test_short_caption_image_question_sends_single_photo_with_caption(db_session):
    question = await _seed_question(db_session, image_path="images/general_021.png")
    user = await _seed_user(db_session)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert len(target.calls) == 1
    assert target.calls[0][0] == "photo"
    assert question.text_de in target.calls[0][1]
    assert target.calls[0][2] is not None


async def test_placeholder_option_image_question_shows_question_text_only(db_session):
    question = await _seed_question(
        db_session, image_path="images/general_021.png", options=["1", "2", "3", "4"]
    )
    user = await _seed_user(db_session)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert target.calls[0][1] == question.text_de


async def test_long_caption_image_question_falls_back_to_photo_plus_text_message(db_session):
    long_option = "x" * 300
    await _seed_question(
        db_session,
        image_path="images/general_021.png",
        options=[long_option, long_option, long_option, long_option],
    )
    user = await _seed_user(db_session)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert len(target.calls) == 2
    assert target.calls[0] == ("photo", None, None)
    assert target.calls[1][0] == "text"
    assert target.calls[1][2] is not None  # the keyboard lives on the text message


# --- translation blockquote + /translations toggle (issue #6) ----------------


async def test_translations_enabled_user_sees_blockquote_with_translated_stem(db_session):
    question = await _seed_question(db_session)
    translation = await _seed_translation(db_session, question)
    user = await _seed_user(db_session, translation_lang="ru", show_translations=True)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    text = target.calls[0][1]
    assert "<blockquote expandable>" in text
    assert "</blockquote>" in text
    assert translation.text in text
    assert question.text_de in text


async def test_translation_lang_none_shows_no_blockquote(db_session):
    question = await _seed_question(db_session)
    await _seed_translation(db_session, question)
    user = await _seed_user(db_session, translation_lang="none", show_translations=True)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert "<blockquote" not in target.calls[0][1]


async def test_show_translations_false_shows_no_blockquote_even_with_real_lang(db_session):
    question = await _seed_question(db_session)
    await _seed_translation(db_session, question)
    user = await _seed_user(db_session, translation_lang="ru", show_translations=False)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert "<blockquote" not in target.calls[0][1]


async def test_placeholder_options_blockquote_has_no_redundant_option_list(db_session):
    question = await _seed_question(
        db_session, image_path="images/general_021.png", options=["1", "2", "3", "4"]
    )
    translation = await _seed_translation(
        db_session, question, text="Which colors...", options=["1", "2", "3", "4"]
    )
    user = await _seed_user(db_session, translation_lang="ru", show_translations=True)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    text = target.calls[0][1]
    assert f"<blockquote expandable>{translation.text}</blockquote>" in text
    assert "1. 1" not in text  # no redundant numbered list, German or translated


async def test_image_question_with_translation_short_caption_carries_translation(db_session):
    question = await _seed_question(db_session, image_path="images/general_021.png")
    translation = await _seed_translation(db_session, question)
    user = await _seed_user(db_session, translation_lang="ru", show_translations=True)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert len(target.calls) == 1
    assert target.calls[0][0] == "photo"
    assert translation.text in target.calls[0][1]


async def test_image_question_with_translation_long_caption_falls_back_to_text_message(
    db_session,
):
    long_option = "x" * 300
    question = await _seed_question(
        db_session,
        image_path="images/general_021.png",
        options=[long_option, long_option, long_option, long_option],
    )
    translation = await _seed_translation(db_session, question)
    user = await _seed_user(db_session, translation_lang="ru", show_translations=True)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    assert len(target.calls) == 2
    assert target.calls[0] == ("photo", None, None)
    assert target.calls[1][0] == "text"
    assert translation.text in target.calls[1][1]  # translation rides the fallback text message


async def test_html_special_characters_are_escaped_in_question_and_translation(db_session):
    question = await _seed_question(
        db_session, text_de="A & B < C?", options=["<opt1>", "opt2", "opt3", "opt4"]
    )
    await _seed_translation(
        db_session, question, text="X & Y < Z?", options=["<t1>", "t2", "t3", "t4"]
    )
    user = await _seed_user(db_session, translation_lang="ru", show_translations=True)
    target = _FakeTarget()

    await send_question(target, db_session, user)

    text = target.calls[0][1]
    assert "A &amp; B &lt; C?" in text
    assert "&lt;opt1&gt;" in text
    assert "X &amp; Y &lt; Z?" in text
    assert "&lt;t1&gt;" in text
    # the only literal HTML tags left are the two blockquote markers we inject ourselves
    stripped = text.replace("<blockquote expandable>", "").replace("</blockquote>", "")
    assert "<" not in stripped


async def test_translations_command_flips_flag_and_replies_localized_confirmation(
    db_session, db_sessionmaker
):
    user = await _seed_user(
        db_session, ui_lang="ru", translation_lang="ru", show_translations=True
    )
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/translations"))

    await db_session.refresh(user)
    assert user.show_translations is False

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[-1].text == t("ru", "translations_off")
    await bot.session.close()


async def test_translations_toggle_off_then_next_question_has_no_blockquote(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    await _seed_translation(db_session, question)
    await _seed_user(db_session, translation_lang="ru", show_translations=True)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/translations"))
    await dp.feed_update(bot, callback_update(update_id=2, chat_id=42, message_id=10, data="next"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert "<blockquote" not in sent[-1].text
    await bot.session.close()


async def test_translations_toggle_on_then_next_question_has_blockquote(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    translation = await _seed_translation(db_session, question)
    await _seed_user(db_session, translation_lang="ru", show_translations=False)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/translations"))
    await dp.feed_update(bot, callback_update(update_id=2, chat_id=42, message_id=10, data="next"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert "<blockquote expandable>" in sent[-1].text
    assert translation.text in sent[-1].text
    await bot.session.close()


async def test_translations_toggle_on_without_real_lang_adds_note(db_session, db_sessionmaker):
    await _seed_user(db_session, ui_lang="en", translation_lang="none", show_translations=False)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/translations"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[-1].text == t("en", "translations_on") + "\n" + t("en", "translations_no_lang")
    await bot.session.close()


@pytest.mark.parametrize("lang", ["de", "en", "ru", "tr"])
def test_translations_no_lang_note_points_to_language_command(lang):
    # /start only offers continue/redo once onboarded; /language picks the
    # translation language (QA 2026-10-02 #15).
    note = t(lang, "translations_no_lang")
    assert "/language" in note
    assert "/start" not in note


# --- one live question (QA 2026-10-02 #1, #3) ---------------------------------


def _served_message_ids(bot) -> list[int]:
    """Message ids the fake transport gave to sent practice questions, in
    send order (the fake numbers sent messages from 100 up)."""
    return [
        key[1]
        for key, value in bot.session._messages.items()
        if value["markup"] and "ans:" in str(value["markup"])
    ]


async def test_concurrent_taps_on_two_options_store_one_answer_matching_the_verdict(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, callback_update(update_id=1, chat_id=42, message_id=10, data="next"))
    [served] = _served_message_ids(bot)

    taps = [
        callback_update(
            update_id=10 + chosen,
            chat_id=42,
            message_id=served,
            data=f"ans:{question.id}:{chosen}:0123",
            text="...",
        )
        for chosen in (0, 1, 0, 2)
    ]
    await asyncio.gather(*(dp.feed_update(bot, tap) for tap in taps), return_exceptions=True)

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    reveals = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert len(reveals) == 1
    verdict = t("de", "answer_correct" if attempts[0].is_correct else "answer_wrong")
    assert reveals[0].text.startswith(verdict)
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 1 + len(taps)


async def test_answer_on_a_superseded_question_message_is_rejected_with_a_toast(
    db_session, db_sessionmaker
):
    question = await _seed_question(db_session)
    await _seed_user(db_session, ui_lang="en")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    # Two "Continue" taps (e.g. /start twice) serve two question messages.
    await dp.feed_update(
        bot, callback_update(update_id=1, chat_id=42, message_id=20, data="onb:continue")
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=21, data="onb:continue")
    )
    old, live = _served_message_ids(bot)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=3, chat_id=42, message_id=old, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )

    assert (await db_session.execute(select(Attempt))).scalars().all() == []
    assert not [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    # the stale message keeps its keyboard (no edit on the toast path)
    assert not [
        c
        for c in bot.session.calls
        if isinstance(c, EditMessageReplyMarkup) and c.message_id == old
    ]
    assert bot.session.calls[-1].text == t("en", "question_stale")

    await dp.feed_update(
        bot,
        callback_update(
            update_id=4, chat_id=42, message_id=live, data=f"ans:{question.id}:0:0123", text="..."
        ),
    )
    assert len((await db_session.execute(select(Attempt))).scalars().all()) == 1


async def test_second_tap_on_the_just_answered_question_gets_a_neutral_toast(
    db_session, db_sessionmaker
):
    # The losing tap of a concurrent double tap used to hear
    # "no longer active, send /start" although [Next] is right there.
    question = await _seed_question(db_session)
    await _seed_user(db_session, ui_lang="en")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(
        bot, callback_update(update_id=1, chat_id=42, message_id=20, data="onb:continue")
    )
    (live,) = _served_message_ids(bot)
    tap = dict(chat_id=42, message_id=live, data=f"ans:{question.id}:0:0123", text="...")
    await dp.feed_update(bot, callback_update(update_id=2, **tap))
    await dp.feed_update(bot, callback_update(update_id=3, **tap))

    assert len((await db_session.execute(select(Attempt))).scalars().all()) == 1
    toast = bot.session.calls[-1].text
    assert toast == "Already answered."
    assert toast != t("en", "question_stale")


# --- progress circles under the answer feedback ---------------------------------


@pytest.mark.parametrize(
    ("reps", "expected"),
    [(None, "⚪⚪⚪"), (0, "🔴⚪⚪"), (1, "🟢⚪⚪"), (2, "🟢🟢⚪"), (3, "🟢🟢🟢"), (5, "🟢🟢🟢")],
)
def test_format_circles_shows_the_five_states(reps, expected):
    assert format_circles(question_progress(reps)) == expected


@pytest.mark.parametrize(
    ("prior_reps", "stepped_today", "chosen", "expected"),
    [
        (None, False, 1, "🔴⚪⚪"),  # first answer wrong
        (None, False, 0, "🟢⚪⚪"),  # first answer correct
        (1, True, 0, "🟢⚪⚪"),  # second correct answer on the same day: no step
        (1, False, 0, "🟢🟢⚪"),
        (2, False, 0, "🟢🟢🟢"),  # learned
        (3, False, 1, "🔴⚪⚪"),  # a wrong answer resets a learned question
    ],
)
async def test_answer_feedback_ends_with_the_circles_after_the_answer(
    db_session, db_sessionmaker, prior_reps, stepped_today, chosen, expected
):
    question = await _seed_question(db_session)
    user = await _seed_user(db_session)
    if prior_reps is not None:
        now = datetime.now(tz=UTC)
        db_session.add(
            SrsState(
                user_id=user.id,
                question_id=question.id,
                reps=prior_reps,
                due_at=now,
                last_reviewed_at=now if stepped_today else now - timedelta(days=2),
            )
        )
        await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1, chat_id=42, message_id=10,
            data=f"ans:{question.id}:{chosen}:0123", text="...",
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[0].text.endswith("\n\n" + expected)
    await bot.session.close()


async def test_a_failed_reveal_edit_saves_nothing_and_the_retap_can_answer(
    db_session, db_sessionmaker
):
    from aiogram.exceptions import TelegramNetworkError

    question = await _seed_question(db_session)
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    real_request = bot.session.make_request
    failures = [1]

    async def flaky_request(bot_, method, timeout=None):
        if isinstance(method, EditMessageText) and failures:
            failures.pop()
            raise TelegramNetworkError(method=method, message="connection reset")
        return await real_request(bot_, method, timeout)

    bot.session.make_request = flaky_request
    tap = dict(chat_id=42, message_id=10, data=f"ans:{question.id}:0:0123", text="...")

    with pytest.raises(TelegramNetworkError):
        await dp.feed_update(bot, callback_update(update_id=1, **tap))

    assert (await db_session.execute(select(Attempt))).scalars().all() == []
    assert (await db_session.execute(select(SrsState))).scalars().all() == []

    await dp.feed_update(bot, callback_update(update_id=2, **tap))

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert "Schwarz-Rot-Gold ✅" in edits[-1].text
    assert len((await db_session.execute(select(Attempt))).scalars().all()) == 1
    await bot.session.close()
