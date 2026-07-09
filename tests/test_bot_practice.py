"""Practice loop: answer flow (correct/wrong/image), attempt recording,
[➡️ Weiter] / [⏹ Stop]. Handler tests use the same fake Bot API transport as
tests/test_bot_start.py; a couple of send_question cases are exercised
directly against a minimal fake target to isolate the caption/text-fallback
formatting logic.
"""

from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageCaption,
    EditMessageReplyMarkup,
    EditMessageText,
    SendMessage,
)
from sqlalchemy import select

from backend.bot.handlers.practice import send_question
from backend.bot.setup import build_dispatcher
from backend.core.i18n import t
from backend.core.models import Attempt, Question, QuestionTranslation, User
from tests.telegram_fakes import callback_update, make_bot, message_update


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
    defaults = dict(tg_user_id=42, ui_lang="de", translation_lang="none", bundesland="BY")
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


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
            update_id=1, chat_id=42, message_id=10, data=f"ans:{question.id}:0", text="..."
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert len(edits) == 1
    assert "Schwarz-Rot-Gold ✅" in edits[0].text
    assert edits[0].reply_markup.inline_keyboard[0][0].callback_data == "next"

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].is_correct is True
    assert attempts[0].chosen_option == 0
    assert attempts[0].mode == "practice"
    await bot.session.close()


async def test_wrong_answer_marks_both_chosen_and_correct_option(db_session, db_sessionmaker):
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
            data=f"ans:{question.id}:0",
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
            data=f"ans:{question.id}:0",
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
            update_id=2, chat_id=42, message_id=100, data=f"ans:{question.id}:0", text="..."
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    stop_row = sent[0].reply_markup.inline_keyboard[1]
    assert stop_row[0].text == t("ru", "stop")
    assert "Welche Farben" in sent[0].text  # the question itself stays German

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[0].reply_markup.inline_keyboard[0][0].text == t("ru", "next")
    await bot.session.close()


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
    tap = dict(chat_id=42, message_id=10, data=f"ans:{question.id}:0", text="...")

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


# --- send_question formatting (direct, no dispatcher needed) -----------------


class _FakeTarget:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    async def answer(self, text, reply_markup=None):
        self.calls.append(("text", text, reply_markup))

    async def answer_photo(self, photo, caption=None, reply_markup=None):
        self.calls.append(("photo", caption, reply_markup))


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
