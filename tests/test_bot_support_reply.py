"""Support replies: the admin answers feedback from the admin group, and the
user answers back by replying to the support answer in the bot chat. Real
Dispatcher routing over the fake Bot API transport (tests/telegram_fakes.py).
"""

from __future__ import annotations

import pytest
from aiogram.methods import SendMessage

from backend.bot.setup import build_dispatcher
from backend.core.config import get_settings
from backend.core.i18n import t
from backend.core.models import User
from tests.telegram_fakes import bot_message, make_bot, message_update

GROUP_ID = -1009999999999
ADMIN_ID = 7000
USER_ID = 1001


@pytest.fixture
def feedback_chat_id(monkeypatch):
    monkeypatch.setenv("FEEDBACK_CHAT_ID", str(GROUP_ID))
    get_settings.cache_clear()
    yield GROUP_ID
    get_settings.cache_clear()


@pytest.fixture
def bot():
    return make_bot()


@pytest.fixture
def dp(db_sessionmaker):
    return build_dispatcher(sessionmaker=db_sessionmaker)


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=USER_ID, ui_lang="ru", translation_lang="none", bundesland="BY")
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    return user


def _sent(bot) -> list[SendMessage]:
    return [c for c in bot.session.calls if isinstance(c, SendMessage)]


def _new_sent(bot, before: int) -> list[SendMessage]:
    return _sent(bot)[before:]


_update_ids = iter(range(1, 10_000))


async def _user_feedback(dp, bot, text="The Why button is broken", tg_user_id=USER_ID) -> int:
    """The user sends /feedback text; returns the group post's message id."""
    before = len(_sent(bot))
    await dp.feed_update(
        bot,
        message_update(
            update_id=next(_update_ids),
            chat_id=tg_user_id,
            text=text,
            reply_to_message=bot_message(
                message_id=11, chat_id=tg_user_id, text=t("ru", "feedback_prompt")
            ),
        ),
    )
    (post,) = [c for c in _new_sent(bot, before) if c.chat_id == GROUP_ID]
    return _message_id_of(bot, post)


def _message_id_of(bot, method: SendMessage) -> int:
    """The id the fake transport gave to a sent message."""
    return bot.session.sent_ids[id(method)]


async def _admin_reply(dp, bot, *, to_message_id: int, to_text: str, text: str, message_id=500):
    """The admin replies in the group to a bot message."""
    await dp.feed_update(
        bot,
        message_update(
            update_id=next(_update_ids),
            chat_id=GROUP_ID,
            chat_type="supergroup",
            from_id=ADMIN_ID,
            message_id=message_id,
            text=text,
            reply_to_message=bot_message(
                message_id=to_message_id,
                chat_id=GROUP_ID,
                chat_type="supergroup",
                from_id=bot.id,
                text=to_text,
            ),
        ),
    )


async def test_admin_reply_to_a_feedback_post_reaches_the_user_with_a_receipt(
    db_session, bot, dp, feedback_chat_id
):
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)
    before = len(_sent(bot))

    await _admin_reply(
        dp, bot, to_message_id=post_id, to_text="(text not used)", text="Fixed <b>now</b> & then"
    )

    dm, receipt = _new_sent(bot, before)
    assert dm.chat_id == USER_ID
    assert dm.text == (
        f"{t('ru', 'support_reply_header')}\n\n"
        "Fixed &lt;b&gt;now&lt;/b&gt; &amp; then\n\n"
        f"{t('ru', 'support_reply_hint')}"
    )
    assert receipt.chat_id == GROUP_ID
    assert receipt.text.startswith("✅")
    assert receipt.reply_parameters.message_id == 500
    await bot.session.close()
