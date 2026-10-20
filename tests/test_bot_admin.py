"""`/admin` owner menu: opens only for ADMIN_USER_ID, shows usage stats."""

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from aiogram.types import InaccessibleMessage, Message, Update
from sqlalchemy import func, select

from backend.bot.setup import build_dispatcher
from backend.core.config import get_settings
from backend.core.models import User
from tests.telegram_fakes import callback_update, make_bot, message_update

ADMIN_ID = 900000001
OTHER_ID = 900000002


@pytest.fixture
def admin_id(monkeypatch):
    monkeypatch.setenv("ADMIN_USER_ID", str(ADMIN_ID))
    get_settings.cache_clear()
    yield ADMIN_ID
    monkeypatch.undo()
    get_settings.cache_clear()


@pytest.fixture
def admin_unset(monkeypatch):
    monkeypatch.setenv("ADMIN_USER_ID", "")
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


def _kinds(calls) -> list[tuple[str, str | None]]:
    return [(type(c).__name__, getattr(c, "text", None)) for c in calls]


def _buttons(markup) -> list[tuple[str, str]]:
    return [(b.text, b.callback_data) for row in markup.inline_keyboard for b in row]


async def _user_count(db_session) -> int:
    return await db_session.scalar(select(func.count()).select_from(User))


async def _feed(db_sessionmaker, update):
    bot = make_bot()
    await build_dispatcher(sessionmaker=db_sessionmaker).feed_update(bot, update)
    await bot.session.close()
    return bot.session.calls


async def test_admin_command_opens_menu_with_stats_button(db_session, db_sessionmaker, admin_id):
    calls = await _feed(
        db_sessionmaker, message_update(update_id=1, chat_id=admin_id, text="/admin")
    )

    sent = [c for c in calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert ("Stats", "admin:stats") in _buttons(sent[0].reply_markup)
    assert await _user_count(db_session) == 0


async def test_stats_button_shows_numbers_with_refresh_button(
    db_session, db_sessionmaker, admin_id
):
    db_session.add(
        User(tg_user_id=OTHER_ID, ui_lang="en", translation_lang="none", bundesland="BE")
    )
    await db_session.commit()

    calls = await _feed(
        db_sessionmaker,
        callback_update(update_id=2, chat_id=admin_id, message_id=50, data="admin:stats"),
    )

    edits = [c for c in calls if isinstance(c, EditMessageText)]
    assert len(edits) == 1
    assert "Users: 1" in edits[0].text
    assert "onboarded 1" in edits[0].text
    assert ("Refresh", "admin:stats") in _buttons(edits[0].reply_markup)
    assert any(isinstance(c, AnswerCallbackQuery) for c in calls)


async def test_refresh_twice_does_not_fail(db_sessionmaker, admin_id):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    for update_id in (3, 4):
        await dp.feed_update(
            bot,
            callback_update(
                update_id=update_id, chat_id=admin_id, message_id=51, data="admin:stats"
            ),
        )
    answers = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert len(answers) == 2
    await bot.session.close()


async def test_non_admin_command_gets_no_reply_and_changes_nothing(
    db_session, db_sessionmaker, admin_id
):
    unknown = await _feed(
        db_sessionmaker, message_update(update_id=5, chat_id=OTHER_ID, text="/nosuchcommand")
    )
    calls = await _feed(
        db_sessionmaker, message_update(update_id=6, chat_id=OTHER_ID, text="/admin")
    )

    assert calls == unknown == []
    assert await _user_count(db_session) == 0


async def test_non_admin_callback_gets_no_reply_and_changes_nothing(
    db_session, db_sessionmaker, admin_id
):
    db_session.add(
        User(tg_user_id=OTHER_ID, ui_lang="en", translation_lang="none", bundesland="BE")
    )
    await db_session.commit()

    calls = await _feed(
        db_sessionmaker,
        callback_update(update_id=7, chat_id=OTHER_ID, message_id=50, data="admin:stats"),
    )

    assert calls == []
    assert await _user_count(db_session) == 1


async def test_unset_admin_id_means_off_for_everyone(db_session, db_sessionmaker, admin_unset):
    """Same as an unknown command / unknown button, for the would-be admin too."""
    for update_id, chat_id in ((8, ADMIN_ID), (9, OTHER_ID)):
        unknown_cb = callback_update(
            update_id=update_id + 40, chat_id=chat_id, message_id=50, data="nosuch:x"
        )
        admin_cb = callback_update(
            update_id=update_id + 40, chat_id=chat_id, message_id=50, data="admin:stats"
        )
        command = message_update(update_id=update_id, chat_id=chat_id, text="/admin")

        assert await _feed(db_sessionmaker, command) == []
        assert _kinds(await _feed(db_sessionmaker, admin_cb)) == _kinds(
            await _feed(db_sessionmaker, unknown_cb)
        )
        assert not any(
            isinstance(c, (SendMessage, EditMessageText))
            for c in await _feed(db_sessionmaker, admin_cb)
        )
    assert await _user_count(db_session) == 0


async def test_admin_command_in_a_group_is_ignored(db_sessionmaker, admin_id):
    calls = await _feed(
        db_sessionmaker,
        message_update(
            update_id=30, chat_id=-100900000009, from_id=admin_id, text="/admin", chat_type="group"
        ),
    )

    assert calls == []


async def test_stats_on_an_inaccessible_message_sends_a_new_message(db_sessionmaker, admin_id):
    update = Update.model_validate(
        {
            "update_id": 60,
            "callback_query": {
                "id": "60",
                "from": {"id": admin_id, "is_bot": False, "first_name": "Test"},
                "message": {
                    "message_id": 50,
                    "date": 0,
                    "chat": {"id": admin_id, "type": "private"},
                },
                "chat_instance": "test-chat-instance",
                "data": "admin:stats",
            },
        }
    )
    assert isinstance(update.callback_query.message, InaccessibleMessage)

    calls = await _feed(db_sessionmaker, update)

    sent = [c for c in calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].chat_id == admin_id
    assert "Users: 0" in sent[0].text
    assert ("Refresh", "admin:stats") in _buttons(sent[0].reply_markup)
    assert any(isinstance(c, AnswerCallbackQuery) for c in calls)


async def test_stats_callback_is_answered_when_the_edit_fails(
    db_sessionmaker, admin_id, monkeypatch
):
    async def broken_edit(self, *args, **kwargs):
        raise TelegramBadRequest(method=None, message="Bad Request: message can't be edited")

    monkeypatch.setattr(Message, "edit_text", broken_edit)

    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    update = callback_update(update_id=61, chat_id=admin_id, message_id=50, data="admin:stats")
    with pytest.raises(TelegramBadRequest):
        await dp.feed_update(bot, update)

    assert any(isinstance(c, AnswerCallbackQuery) for c in bot.session.calls)
    await bot.session.close()


async def test_stats_callback_is_registered_without_a_lambda():
    from backend.bot.handlers import create_router

    handlers = create_router().callback_query.handlers
    assert not any(f.callback.__name__ == "<lambda>" for h in handlers for f in h.filters)
