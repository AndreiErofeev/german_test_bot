"""`/start` onboarding: UI language -> translation language -> Bundesland,
buttons only, stored on backend.core.models.User. A returning, fully
onboarded user gets a continue-or-redo choice instead of a silent reset.

Uses a fake aiogram Bot API transport (tests/telegram_fakes.py) so
`Dispatcher.feed_update` drives the real routing exactly as production does.
"""

import pytest
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from sqlalchemy import select

from backend.bot.setup import build_dispatcher
from backend.core.exam import EXAM_GENERAL_COUNT, EXAM_STATE_COUNT
from backend.core.i18n import CHOOSE_UI_LANG_PROMPT, UI_LANGS, t
from backend.core.models import Question, User
from tests.telegram_fakes import callback_update, make_bot, message_update, start_update

WELCOME_TEXTS = {lang: t(lang, "welcome_new") for lang in UI_LANGS}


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


async def _get_user(db_session, tg_user_id: int) -> User:
    result = await db_session.execute(select(User).where(User.tg_user_id == tg_user_id))
    return result.scalar_one()


@pytest.mark.parametrize(
    ("client_code", "welcome_lang"),
    [
        ("de", "de"),
        ("en", "en"),
        ("ru", "ru"),
        ("tr", "tr"),
        ("en-US", "en"),
        ("ru-RU", "ru"),
        ("DE_at", "de"),
        ("pt-br", "en"),
        ("uk", "en"),
        (None, "en"),
    ],
)
async def test_fresh_user_start_shows_welcome_above_unchanged_language_picker(
    client_code, welcome_lang, db_sessionmaker
):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(update_id=1, chat_id=42, text="/start", language_code=client_code),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == f"{WELCOME_TEXTS[welcome_lang]}\n\n{CHOOSE_UI_LANG_PROMPT}"
    labels = {btn.text for row in sent[0].reply_markup.inline_keyboard for btn in row}
    assert labels == {"Deutsch", "English", "Русский", "Türkçe"}
    await bot.session.close()


async def test_welcome_texts_are_short_and_say_setup_takes_three_taps():
    for lang in UI_LANGS:
        text = t(lang, "welcome_new")
        assert len(text.splitlines()) <= 5, lang
        assert "3" in text, lang
    assert len({t(lang, "welcome_new") for lang in UI_LANGS}) == len(UI_LANGS)


async def test_start_for_user_with_ui_lang_but_missing_steps_has_no_welcome(
    db_session, db_sessionmaker
):
    db_session.add(User(tg_user_id=42, ui_lang="de"))
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, message_update(update_id=1, chat_id=42, text="/start", language_code="en")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert [m.text for m in sent] == [t("de", "choose_translation_lang")]
    await bot.session.close()


async def test_start_twice_before_choosing_a_language_shows_the_welcome_both_times(
    db_session, db_sessionmaker
):
    db_session.add(User(tg_user_id=42))
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    for update_id in (1, 2):
        await dp.feed_update(
            bot, message_update(update_id=update_id, chat_id=42, text="/start", language_code="de")
        )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    expected = f"{t('de', 'welcome_new')}\n\n{CHOOSE_UI_LANG_PROMPT}"
    assert [m.text for m in sent] == [expected, expected]
    await bot.session.close()


async def test_returning_user_start_has_no_welcome_text(db_session, db_sessionmaker):
    db_session.add(User(tg_user_id=42, ui_lang="en", translation_lang="ru", bundesland="BY"))
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, message_update(update_id=1, chat_id=42, text="/start", language_code="de")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert [m.text for m in sent] == [t("en", "welcome_back")]
    await bot.session.close()


async def test_redo_setup_shows_plain_language_picker_without_welcome(
    db_session, db_sessionmaker
):
    db_session.add(User(tg_user_id=42, ui_lang="en", translation_lang="ru", bundesland="BY"))
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/start"))

    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=100, data="onb:redo")
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert [e.text for e in edits] == [CHOOSE_UI_LANG_PROMPT]
    await bot.session.close()


@pytest.mark.parametrize("lang", UI_LANGS)
async def test_choosing_ui_lang_advances_to_localized_translation_step(lang, db_sessionmaker):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, start_update(update_id=1, chat_id=42))

    await dp.feed_update(
        bot,
        callback_update(update_id=2, chat_id=42, message_id=10, data=f"onb:ui:{lang}"),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert len(edits) == 1
    assert edits[0].text == t(lang, "choose_translation_lang")
    await bot.session.close()


async def test_choosing_translation_lang_advances_to_bundesland_step(db_sessionmaker):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, start_update(update_id=1, chat_id=42))
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data="onb:ui:en")
    )

    await dp.feed_update(
        bot, callback_update(update_id=3, chat_id=42, message_id=10, data="onb:tr:none")
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[-1].text == t("en", "choose_bundesland")
    buttons = [btn for row in edits[-1].reply_markup.inline_keyboard for btn in row]
    assert len(buttons) == 16
    assert all(btn.callback_data.startswith("onb:bl:") for btn in buttons)
    await bot.session.close()


async def test_rerunning_start_mid_onboarding_resumes_at_the_next_missing_step(
    db_session, db_sessionmaker
):
    # ui_lang is set but translation_lang/bundesland aren't — e.g. the user
    # abandoned onboarding after step 1 and comes back later.
    user = User(tg_user_id=42, ui_lang="en")
    db_session.add(user)
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, start_update(chat_id=42))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t("en", "choose_translation_lang")
    await bot.session.close()


async def test_full_onboarding_stores_all_three_choices_and_sends_first_question(
    db_session, db_sessionmaker
):
    await _seed_question(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, start_update(update_id=1, chat_id=42))
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data="onb:ui:en")
    )
    await dp.feed_update(
        bot, callback_update(update_id=3, chat_id=42, message_id=10, data="onb:tr:none")
    )
    await dp.feed_update(
        bot, callback_update(update_id=4, chat_id=42, message_id=10, data="onb:bl:BY")
    )

    user = await _get_user(db_session, 42)
    assert user.ui_lang == "en"
    assert user.translation_lang == "none"
    assert user.bundesland == "BY"

    sent_messages = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    # the initial /start prompt, plus the first practice question
    assert len(sent_messages) == 2
    assert "Welche Farben" in sent_messages[-1].text
    await bot.session.close()


async def test_setup_done_message_includes_localized_orientation_line(
    db_session, db_sessionmaker
):
    await _seed_question(db_session)
    user = User(tg_user_id=42, ui_lang="ru", translation_lang="none")
    db_session.add(user)
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, callback_update(update_id=1, chat_id=42, message_id=10, data="onb:bl:BY")
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert t("ru", "setup_done") in edits[-1].text
    assert t("ru", "practice_orientation") in edits[-1].text
    await bot.session.close()


async def test_duplicate_bundesland_tap_sends_only_one_first_question(db_session, db_sessionmaker):
    # Double-tap / duplicate callback delivery on the last onboarding step
    # must neither blow up on the no-op edit nor serve two first questions.
    await _seed_question(db_session)
    user = User(tg_user_id=42, ui_lang="en", translation_lang="none")
    db_session.add(user)
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, callback_update(update_id=1, chat_id=42, message_id=10, data="onb:bl:BY")
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data="onb:bl:BY")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1  # exactly one first question
    await bot.session.close()


async def test_forged_onboarding_callback_values_are_ignored(db_session, db_sessionmaker):
    # Callback data is attacker-controlled (any Telegram client can send an
    # arbitrary string as a button tap). An unrecognized onb:ui:/onb:tr:/
    # onb:bl: fragment must not be written to the user row - just acked, no
    # edit, no crash.
    user = User(tg_user_id=42, ui_lang="de", translation_lang="none", bundesland="BY")
    db_session.add(user)
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, callback_update(update_id=1, chat_id=42, message_id=10, data="onb:ui:xx")
    )
    await dp.feed_update(
        bot, callback_update(update_id=2, chat_id=42, message_id=10, data="onb:tr:xx")
    )
    await dp.feed_update(
        bot, callback_update(update_id=3, chat_id=42, message_id=10, data="onb:bl:ZZ")
    )

    refreshed = await _get_user(db_session, 42)
    assert refreshed.ui_lang == "de"
    assert refreshed.translation_lang == "none"
    assert refreshed.bundesland == "BY"

    assert not any(isinstance(c, EditMessageText) for c in bot.session.calls)
    assert not any(isinstance(c, SendMessage) for c in bot.session.calls)
    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 3
    await bot.session.close()


async def test_returning_onboarded_user_gets_continue_or_redo_choice(db_session, db_sessionmaker):
    user = User(tg_user_id=42, ui_lang="de", translation_lang="none", bundesland="BY")
    db_session.add(user)
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, start_update(chat_id=42))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t("de", "welcome_back")
    callback_data = {
        btn.callback_data for row in sent[0].reply_markup.inline_keyboard for btn in row
    }
    assert callback_data == {"onb:continue", "onb:redo"}
    await bot.session.close()


async def test_redo_setup_does_not_wipe_existing_profile(db_session, db_sessionmaker):
    user = User(tg_user_id=42, ui_lang="de", translation_lang="none", bundesland="BY")
    db_session.add(user)
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, callback_update(update_id=1, chat_id=42, message_id=10, data="onb:redo")
    )

    refreshed = await _get_user(db_session, 42)
    assert refreshed.ui_lang == "de"
    assert refreshed.translation_lang == "none"
    assert refreshed.bundesland == "BY"

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[-1].text == CHOOSE_UI_LANG_PROMPT
    await bot.session.close()


async def test_continue_practicing_sends_a_question_without_touching_setup(
    db_session, db_sessionmaker
):
    await _seed_question(db_session)
    user = User(tg_user_id=42, ui_lang="de", translation_lang="none", bundesland="BY")
    db_session.add(user)
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, callback_update(update_id=1, chat_id=42, message_id=10, data="onb:continue")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert any("Welche Farben" in c.text for c in sent)

    refreshed = await _get_user(db_session, 42)
    assert refreshed.ui_lang == "de"
    assert refreshed.bundesland == "BY"
    await bot.session.close()


@pytest.mark.parametrize(
    "data",
    [
        "onb:ui:en",
        "onb:tr:ru",
        "set:ui:en",
        "set:tr:ru",
        "set:bl:BE",
        "rem:set:8",
        "next",
        "examstart:go",
    ],
)
async def test_double_tap_on_an_editing_button_is_absorbed_and_answered(
    db_session, db_sessionmaker, data
):
    """QA 2026-10-02 #14: the second tap's edit is a no-op that Telegram
    rejects with "message is not modified"; try_edit must absorb it, and
    both taps must still get their callback answered."""
    # a full exam pool, so "next" and "examstart:go" have questions to serve
    for n in range(1, EXAM_GENERAL_COUNT + 1):
        await _seed_question(db_session, catalog_number=n)
    for n in range(1, EXAM_STATE_COUNT + 1):
        await _seed_question(db_session, catalog_number=n, scope="BY")
    db_session.add(User(tg_user_id=42, ui_lang="en", translation_lang="none", bundesland="BY"))
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    for update_id in (1, 2):
        await dp.feed_update(
            bot, callback_update(update_id=update_id, chat_id=42, message_id=10, data=data)
        )

    acks = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(acks) == 2
    await bot.session.close()


@pytest.mark.parametrize(
    ("client_code", "expected_lang"),
    [("en-US", "en"), ("ru-RU", "ru"), ("de", "de"), ("uk", "en"), (None, "en")],
)
async def test_unonboarded_command_replies_in_the_welcome_language(
    client_code, expected_lang, db_sessionmaker
):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(update_id=1, chat_id=42, text="/exam", language_code=client_code),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert [m.text for m in sent] == [t(expected_lang, "needs_onboarding")]
    await bot.session.close()
