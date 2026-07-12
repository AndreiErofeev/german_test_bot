"""`/language` and `/land` (issue #13, design §6): settings commands that
re-run the matching onboarding steps, reusing onboarding's own prompts,
keyboards and callbacks (`onb:ui:` / `onb:tr:` / `onb:bl:`) - so answering
them behaves exactly like the "Redo setup" path from issue #5.
"""

from __future__ import annotations

from aiogram.methods import EditMessageText, SendMessage
from sqlalchemy import select

from backend.bot.setup import build_dispatcher
from backend.core.i18n import CHOOSE_UI_LANG_PROMPT, t
from backend.core.models import Question, User
from tests.telegram_fakes import callback_update, make_bot, message_update

TG_USER_ID = 4242


async def _seed_onboarded_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=TG_USER_ID, ui_lang="en", translation_lang="ru", bundesland="BY")
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _seed_question(db_session) -> Question:
    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Frage?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    db_session.add(question)
    await db_session.commit()
    return question


async def test_language_command_restarts_language_steps(db_session, db_sessionmaker):
    await _seed_onboarded_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/language"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == CHOOSE_UI_LANG_PROMPT
    callbacks = {btn.callback_data for row in sent[0].reply_markup.inline_keyboard for btn in row}
    assert callbacks == {"onb:ui:de", "onb:ui:en", "onb:ui:ru", "onb:ui:tr"}
    await bot.session.close()


async def test_language_choice_after_command_updates_user_via_onboarding_callbacks(
    db_session, db_sessionmaker
):
    """The buttons /language sends are onboarding's own: tapping a UI
    language advances to the translation-language step and stores the value.
    """
    user = await _seed_onboarded_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/language"))
    await dp.feed_update(
        bot,
        callback_update(
            update_id=2,
            chat_id=TG_USER_ID,
            message_id=100,  # the fake transport numbers sent messages from 100
            data="onb:ui:tr",
            text=CHOOSE_UI_LANG_PROMPT,
        ),
    )

    await db_session.refresh(user)
    assert user.ui_lang == "tr"
    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[-1].text == t("tr", "choose_translation_lang")
    await bot.session.close()


async def test_land_command_shows_localized_bundesland_step(db_session, db_sessionmaker):
    await _seed_onboarded_user(db_session, ui_lang="ru")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/land"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t("ru", "choose_bundesland")
    callbacks = {btn.callback_data for row in sent[0].reply_markup.inline_keyboard for btn in row}
    assert "onb:bl:BY" in callbacks
    assert len(callbacks) == 16
    await bot.session.close()


async def test_land_choice_after_command_updates_bundesland(db_session, db_sessionmaker):
    user = await _seed_onboarded_user(db_session, bundesland="BY")
    await _seed_question(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/land"))
    await dp.feed_update(
        bot,
        callback_update(
            update_id=2,
            chat_id=TG_USER_ID,
            message_id=100,
            data="onb:bl:BE",
            text=t("en", "choose_bundesland"),
        ),
    )

    await db_session.refresh(user)
    assert user.bundesland == "BE"
    await bot.session.close()


async def test_language_command_works_for_fresh_user(db_session, db_sessionmaker):
    """/language before onboarding just starts the language step - no crash,
    a bare user row is created."""
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=77, text="/language"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[0].text == CHOOSE_UI_LANG_PROMPT
    result = await db_session.execute(select(User).where(User.tg_user_id == 77))
    assert result.scalar_one_or_none() is not None
    await bot.session.close()


async def test_land_command_for_fresh_user_falls_back_to_german(db_session, db_sessionmaker):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=78, text="/land"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[0].text == t("de", "choose_bundesland")
    await bot.session.close()
