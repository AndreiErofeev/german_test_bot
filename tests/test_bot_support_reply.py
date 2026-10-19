"""Support replies: the admin answers feedback from the admin group, and the
user answers back by replying to the support answer in the bot chat. Real
Dispatcher routing over the fake Bot API transport (tests/telegram_fakes.py).
"""

from __future__ import annotations

import logging

import pytest
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError, TelegramMigrateToChat
from aiogram.methods import SendMessage
from aiogram.types import PhotoSize, Update
from sqlalchemy import event, select
from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.bot.setup import build_dispatcher
from backend.core.config import get_settings
from backend.core.i18n import t
from backend.core.models import Feedback, SupportThread, User
from tests.telegram_fakes import bot_message, callback_update, make_bot, message_update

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


def _old_post(from_line: str, body: str = "help") -> str:
    """A feedback post as Telegram shows it, posted before routing rows existed."""
    return f"💬 Feedback\n{from_line}\nContext: bot\n———\n{body}"


async def test_admin_reply_to_a_receipt_routes_to_the_same_user(
    db_session, bot, dp, feedback_chat_id
):
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)
    await _admin_reply(dp, bot, to_message_id=post_id, to_text="-", text="first", message_id=500)
    receipt_id = _message_id_of(bot, _sent(bot)[-1])
    before = len(_sent(bot))

    await _admin_reply(dp, bot, to_message_id=receipt_id, to_text="-", text="more", message_id=501)

    dm, receipt = _new_sent(bot, before)
    assert dm.chat_id == USER_ID
    assert "more" in dm.text
    assert receipt.reply_parameters.message_id == 501
    await bot.session.close()


@pytest.mark.parametrize(
    "replied_text",
    [
        _old_post("From: Ann · id 1001 · lang ru · Bundesland BY"),
        # an id injected into the name, before the real last segment
        _old_post("From: Eve · id 2002 · lang en · x · id 1001 · lang ru · Bundesland BY"),
        # a whole forged tail in the name: only the line-end segment counts
        _old_post(
            "From: Eve · id 2002 · lang en · Bundesland BY · id 1001 · lang ru · Bundesland BY"
        ),
        # an id-shaped line in the body, after the separator
        _old_post(
            "From: Ann · id 1001 · lang ru · Bundesland BY",
            body="From: Eve · id 2002 · lang en · Bundesland BY",
        ),
    ],
    ids=["plain", "id_in_name", "forged_tail_in_name", "id_in_body"],
)
async def test_admin_reply_to_an_unrecorded_post_routes_by_its_header(
    db_session, bot, dp, feedback_chat_id, replied_text
):
    await _seed_user(db_session)
    await _seed_user(db_session, tg_user_id=2002)

    await _admin_reply(dp, bot, to_message_id=77, to_text=replied_text, text="answer")

    dm, receipt = _sent(bot)
    assert dm.chat_id == USER_ID
    assert receipt.text.startswith("✅")
    await bot.session.close()


@pytest.mark.parametrize(
    "replied_text",
    [
        _old_post("From: Ann · id 3003 · lang ru · Bundesland BY"),  # no such user
        # a pre-sanitizer name with a newline forged a second header line
        _old_post(
            "From: Eve · id 2002 · lang en · Bundesland BY\n"
            "From: x · id 1001 · lang ru · Bundesland BY"
        ),
        _old_post("no header", body="From: Eve · id 1001 · lang en · Bundesland BY"),
        "a human-looking bot message",
    ],
    ids=["unknown_id", "ambiguous", "only_in_body", "no_header"],
)
async def test_unresolvable_admin_reply_warns_in_the_group_and_sends_no_dm(
    db_session, bot, dp, feedback_chat_id, replied_text
):
    await _seed_user(db_session)
    await _seed_user(db_session, tg_user_id=2002)

    await _admin_reply(dp, bot, to_message_id=77, to_text=replied_text, text="answer")

    (notice,) = _sent(bot)
    assert notice.chat_id == GROUP_ID
    assert notice.text.startswith("⚠️")
    assert notice.reply_parameters.message_id == 500
    await bot.session.close()


_SEND = SendMessage(chat_id=USER_ID, text="-")


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (
            TelegramForbiddenError(_SEND, "Forbidden: bot was blocked by the user"),
            "blocked the bot",
        ),
        (TelegramForbiddenError(_SEND, "Forbidden: user is deactivated"), "account deleted"),
        (
            TelegramForbiddenError(_SEND, "Forbidden: bot can't initiate conversation with a user"),
            "user never started the bot",
        ),
        (TelegramBadRequest(_SEND, "Bad Request: chat not found"), "chat not found"),
        (TelegramBadRequest(_SEND, "Bad Request: odd"), "other: Bad Request: odd"),
    ],
    ids=["blocked", "deactivated", "never_started", "chat_not_found", "other"],
)
async def test_undeliverable_answer_gets_a_named_failure_receipt(
    db_session, bot, dp, feedback_chat_id, error, reason
):
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)
    bot.session.send_errors[USER_ID] = error
    before = len(_sent(bot))

    await _admin_reply(dp, bot, to_message_id=post_id, to_text="-", text="answer")

    attempted_dm, receipt = _new_sent(bot, before)
    assert attempted_dm.chat_id == USER_ID
    assert receipt.chat_id == GROUP_ID
    assert receipt.text == f"❌ Not delivered to id {USER_ID}: {reason}"
    assert receipt.reply_parameters.message_id == 500
    await bot.session.close()


async def test_group_messages_that_are_not_replies_to_the_bot_are_ignored(
    db_session, bot, dp, feedback_chat_id
):
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)
    before = len(_sent(bot))

    # plain message in the group
    await dp.feed_update(
        bot,
        message_update(
            update_id=next(_update_ids),
            chat_id=GROUP_ID,
            chat_type="supergroup",
            from_id=ADMIN_ID,
            text="note to self",
        ),
    )
    # reply to a human's message that quotes a feedback header
    await dp.feed_update(
        bot,
        message_update(
            update_id=next(_update_ids),
            chat_id=GROUP_ID,
            chat_type="supergroup",
            from_id=ADMIN_ID,
            text="answer",
            reply_to_message=bot_message(
                message_id=post_id,
                chat_id=GROUP_ID,
                chat_type="supergroup",
                from_id=ADMIN_ID,
                is_bot=False,
                text=_old_post("From: Ann · id 1001 · lang ru · Bundesland BY"),
            ),
        ),
    )

    assert _new_sent(bot, before) == []
    await bot.session.close()


async def test_non_text_admin_reply_gets_a_notice_and_no_dm(db_session, bot, dp, feedback_chat_id):
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)
    before = len(_sent(bot))
    update = message_update(
        update_id=next(_update_ids),
        chat_id=GROUP_ID,
        chat_type="supergroup",
        from_id=ADMIN_ID,
        message_id=500,
        text="placeholder",
        reply_to_message=bot_message(
            message_id=post_id,
            chat_id=GROUP_ID,
            chat_type="supergroup",
            from_id=bot.id,
            text="-",
        ),
    )
    sticker = update.message.model_copy(update={"text": None})

    await dp.feed_update(bot, update.model_copy(update={"message": sticker}))

    (notice,) = _new_sent(bot, before)
    assert notice.chat_id == GROUP_ID
    assert notice.text.startswith("⚠️")
    await bot.session.close()


async def _answered_user(dp, bot, db_session) -> int:
    """A user with feedback answered by the admin; returns the DM answer's id."""
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)
    await _admin_reply(dp, bot, to_message_id=post_id, to_text="-", text="answer")
    (dm,) = [c for c in _sent(bot) if c.chat_id == USER_ID and "answer" in c.text]
    return _message_id_of(bot, dm)


async def _user_message(dp, bot, text: str, reply_to: dict | None = None) -> None:
    await dp.feed_update(
        bot,
        message_update(
            update_id=next(_update_ids),
            chat_id=USER_ID,
            text=text,
            first_name="Ann",
            reply_to_message=reply_to,
        ),
    )


def _dm_from_bot(bot, message_id: int, text: str = "-") -> dict:
    return bot_message(message_id=message_id, chat_id=USER_ID, from_id=bot.id, text=text)


async def test_user_reply_to_an_answer_goes_to_the_group_thread_and_is_confirmed(
    db_session, bot, dp, feedback_chat_id
):
    answer_id = await _answered_user(dp, bot, db_session)
    receipt_id = _message_id_of(bot, _sent(bot)[-1])
    before = len(_sent(bot))

    await _user_message(dp, bot, "Still broken <here>", reply_to=_dm_from_bot(bot, answer_id))

    post, confirmation = _new_sent(bot, before)
    assert post.chat_id == GROUP_ID
    assert post.reply_parameters.message_id == receipt_id
    assert post.text == (
        "↩️ Reply from user\n"
        "From: Ann · id 1001 · lang ru · Bundesland BY\n"
        "Context: reply to support\n"
        "———\n"
        "Still broken &lt;here&gt;"
    )
    assert (confirmation.chat_id, confirmation.text) == (USER_ID, t("ru", "support_reply_sent"))
    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert [r.text for r in rows] == ["The Why button is broken", "Still broken <here>"]

    # the admin can answer the forwarded reply again
    before = len(_sent(bot))
    await _admin_reply(
        dp, bot, to_message_id=_message_id_of(bot, post), to_text="-", text="again", message_id=600
    )
    dm, receipt = _new_sent(bot, before)
    assert dm.chat_id == USER_ID
    assert "again" in dm.text
    assert receipt.text.startswith("✅")
    await bot.session.close()


async def test_dm_messages_that_are_not_replies_to_an_answer_route_as_before(
    db_session, bot, dp, feedback_chat_id
):
    answer_id = await _answered_user(dp, bot, db_session)
    before = len(_sent(bot))

    # plain text, and a reply to another bot message: no handler, as before
    await _user_message(dp, bot, "hello")
    await _user_message(dp, bot, "hello", reply_to=_dm_from_bot(bot, 12345, "a question"))
    assert _new_sent(bot, before) == []

    # a command sent as a reply to the answer still runs the command
    await _user_message(dp, bot, "/exam", reply_to=_dm_from_bot(bot, answer_id))
    (exam_intro,) = _new_sent(bot, before)
    assert (exam_intro.chat_id, exam_intro.text) == (USER_ID, t("ru", "exam_framing_intro"))

    # the /feedback ForceReply flow is unchanged
    before = len(_sent(bot))
    await _user_message(
        dp, bot, "new idea", reply_to=_dm_from_bot(bot, 13, t("ru", "feedback_prompt"))
    )
    post, thanks = _new_sent(bot, before)
    assert post.text.startswith("💬 Feedback\n")
    assert post.reply_parameters is None
    assert (thanks.chat_id, thanks.text) == (USER_ID, t("ru", "feedback_thanks"))
    await bot.session.close()


async def test_user_reply_to_an_answer_with_the_feature_off_is_ignored(
    db_session, bot, dp, feedback_chat_id, monkeypatch
):
    answer_id = await _answered_user(dp, bot, db_session)
    monkeypatch.setenv("FEEDBACK_CHAT_ID", "")
    get_settings.cache_clear()
    before = len(_sent(bot))

    await _user_message(dp, bot, "hello?", reply_to=_dm_from_bot(bot, answer_id))

    assert _new_sent(bot, before) == []
    await bot.session.close()


async def _group_command(dp, bot, text: str, chat_id: int = GROUP_ID, message_id: int = 700):
    await dp.feed_update(
        bot,
        message_update(
            update_id=next(_update_ids),
            chat_id=chat_id,
            chat_type="supergroup",
            from_id=ADMIN_ID,
            message_id=message_id,
            text=text,
        ),
    )


async def test_reply_command_sends_the_answer_and_echoes_it_to_the_group(
    db_session, bot, dp, feedback_chat_id
):
    await _seed_user(db_session)

    await _group_command(dp, bot, "/reply 1001 Hello <there>\nsecond line")

    dm, echo = _sent(bot)
    assert dm.chat_id == USER_ID
    assert dm.text == (
        f"{t('ru', 'support_reply_header')}\n\n"
        "Hello &lt;there&gt;\nsecond line\n\n"
        f"{t('ru', 'support_reply_hint')}"
    )
    assert echo.chat_id == GROUP_ID
    assert echo.reply_parameters is None
    assert echo.text.startswith("✅")
    assert "1001" in echo.text
    assert "Hello &lt;there&gt;\nsecond line" in echo.text

    # the echo is part of the thread: a reply to it reaches the user
    before = len(_sent(bot))
    await _admin_reply(dp, bot, to_message_id=_message_id_of(bot, echo), to_text="-", text="p.s.")
    dm, _ = _new_sent(bot, before)
    assert dm.chat_id == USER_ID
    await bot.session.close()


async def test_reply_command_reports_a_failed_delivery_in_the_echo(
    db_session, bot, dp, feedback_chat_id
):
    await _seed_user(db_session)
    bot.session.blocked_chat_ids.add(USER_ID)

    await _group_command(dp, bot, "/reply 1001 hi")

    _attempted_dm, echo = _sent(bot)
    assert echo.text.startswith("❌")
    assert "blocked the bot" in echo.text
    await bot.session.close()


@pytest.mark.parametrize("text", ["/reply", "/reply 1001", "/reply abc hi", "/reply 1001   "])
async def test_reply_command_with_bad_args_answers_with_usage(
    db_session, bot, dp, feedback_chat_id, text
):
    await _seed_user(db_session)

    await _group_command(dp, bot, text)

    (usage,) = _sent(bot)
    assert usage.chat_id == GROUP_ID
    assert "Usage: /reply" in usage.text
    assert usage.reply_parameters.message_id == 700
    await bot.session.close()


async def test_reply_command_outside_the_admin_group_does_nothing_visible(
    db_session, bot, dp, feedback_chat_id
):
    await _seed_user(db_session)
    await _seed_user(db_session, tg_user_id=2002)

    # from a user's DM, and from another group
    await _user_message(dp, bot, "/reply 2002 hi")
    await _group_command(dp, bot, "/reply 2002 hi", chat_id=-100555)

    assert _sent(bot) == []
    await bot.session.close()


def _tg_len(text: str) -> int:
    """Length in Telegram units (UTF-16 code units)."""
    return len(text.encode("utf-16-le")) // 2


@pytest.mark.parametrize("answer", ["x" * 4096, "😀" * 3000], ids=["ascii", "emoji"])
async def test_a_too_long_answer_is_cut_to_one_message_and_the_receipt_says_so(
    db_session, bot, dp, feedback_chat_id, answer
):
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)
    before = len(_sent(bot))

    await _admin_reply(dp, bot, to_message_id=post_id, to_text="-", text=answer)

    dm, receipt = _new_sent(bot, before)
    assert _tg_len(dm.text) <= 4096
    assert dm.text.endswith(f"…\n\n{t('ru', 'support_reply_hint')}")
    assert receipt.text.startswith("✅")
    assert "(truncated)" in receipt.text
    await bot.session.close()


async def test_a_short_answer_receipt_does_not_say_truncated(db_session, bot, dp, feedback_chat_id):
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)

    await _admin_reply(dp, bot, to_message_id=post_id, to_text="-", text="😀" * 10)

    assert "(truncated)" not in _sent(bot)[-1].text
    await bot.session.close()


async def test_reply_command_with_emoji_heavy_text_fits_dm_and_echo(
    db_session, bot, dp, feedback_chat_id
):
    await _seed_user(db_session)

    await _group_command(dp, bot, "/reply 1001 " + "😀" * 2040)

    dm, echo = _sent(bot)
    assert _tg_len(dm.text) <= 4096
    assert _tg_len(echo.text) <= 4096
    assert echo.text.endswith("…")
    assert "(truncated)" in echo.text
    await bot.session.close()


async def test_after_delete_me_a_reply_to_an_old_answer_is_not_forwarded(
    db_session, bot, dp, feedback_chat_id
):
    answer_id = await _answered_user(dp, bot, db_session)
    await dp.feed_update(
        bot,
        callback_update(
            update_id=next(_update_ids),
            chat_id=USER_ID,
            message_id=10,
            data="delme:yes",
            text=t("ru", "delete_confirm_prompt"),
        ),
    )
    before = len(_sent(bot))

    await _user_message(dp, bot, "hello?", reply_to=_dm_from_bot(bot, answer_id))

    assert _new_sent(bot, before) == []
    assert (await db_session.execute(select(User))).scalars().all() == []
    await bot.session.close()


async def test_admin_photo_reply_sends_its_caption(db_session, bot, dp, feedback_chat_id):
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)
    before = len(_sent(bot))
    update = message_update(
        update_id=next(_update_ids),
        chat_id=GROUP_ID,
        chat_type="supergroup",
        from_id=ADMIN_ID,
        message_id=500,
        text="placeholder",
        reply_to_message=bot_message(
            message_id=post_id, chat_id=GROUP_ID, chat_type="supergroup", from_id=bot.id, text="-"
        ),
    )
    photo = update.message.model_copy(
        update={
            "text": None,
            "caption": "hi",
            "photo": [PhotoSize(file_id="f", file_unique_id="f", width=1, height=1)],
        }
    )

    await dp.feed_update(bot, update.model_copy(update={"message": photo}))

    dm, receipt = _new_sent(bot, before)
    assert dm.chat_id == USER_ID
    assert "\n\nhi\n\n" in dm.text
    assert receipt.text.startswith("✅")
    await bot.session.close()


@pytest.mark.parametrize("text", ["y" * 4096, "😀" * 2048], ids=["ascii", "emoji"])
async def test_a_maximum_length_user_reply_still_reaches_the_group(
    db_session, bot, dp, feedback_chat_id, text
):
    answer_id = await _answered_user(dp, bot, db_session)
    before = len(_sent(bot))

    await _user_message(dp, bot, text, reply_to=_dm_from_bot(bot, answer_id))

    post, confirmation = _new_sent(bot, before)
    assert post.chat_id == GROUP_ID
    assert _tg_len(post.text) <= 4096
    assert post.text.endswith("…")
    assert confirmation.text == t("ru", "support_reply_sent")
    await bot.session.close()


async def test_failed_group_post_still_confirms_and_logs_the_feedback_id(
    db_session, bot, dp, feedback_chat_id, caplog
):
    answer_id = await _answered_user(dp, bot, db_session)
    bot.session.blocked_chat_ids.add(GROUP_ID)
    before = len(_sent(bot))

    with caplog.at_level(logging.ERROR):
        await _user_message(dp, bot, "are you there?", reply_to=_dm_from_bot(bot, answer_id))

    _failed_post, confirmation = _new_sent(bot, before)
    assert (confirmation.chat_id, confirmation.text) == (USER_ID, t("ru", "support_reply_sent"))
    row = (
        (await db_session.execute(select(Feedback).order_by(Feedback.id.desc()))).scalars().first()
    )
    assert row.text == "are you there?"
    errors = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert any(f"Feedback {row.id} " in message for message in errors), errors
    await bot.session.close()


async def test_a_failed_routing_insert_does_not_break_the_feedback_flow(
    db_session, bot, dp, feedback_chat_id
):
    await _seed_user(db_session)
    # the fake's first message id is 100: the group post's routing row clashes
    db_session.add(SupportThread(chat_id=GROUP_ID, message_id=100, tg_user_id=2002))
    await db_session.commit()

    await _user_feedback(dp, bot)

    post, thanks = _sent(bot)
    assert post.chat_id == GROUP_ID
    assert (thanks.chat_id, thanks.text) == (USER_ID, t("ru", "feedback_thanks"))
    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert [r.text for r in rows] == ["The Why button is broken"]
    await bot.session.close()


async def test_other_admin_group_messages_run_no_user_handler(
    db_session, bot, dp, feedback_chat_id
):
    for text in ("/start", "/stats", "/feedback", "/exam", "hello"):
        await _group_command(dp, bot, text)
    await _admin_reply(dp, bot, to_message_id=77, to_text="-", text="/stats")

    assert _sent(bot) == []
    assert (await db_session.execute(select(User))).scalars().all() == []
    await bot.session.close()


async def test_group_upgraded_to_a_supergroup_logs_the_new_chat_id(
    db_session, bot, dp, feedback_chat_id, caplog
):
    await _seed_user(db_session)
    bot.session.send_errors[GROUP_ID] = TelegramMigrateToChat(
        SendMessage(chat_id=GROUP_ID, text="-"),
        "Bad Request: group chat was upgraded to a supergroup chat",
        migrate_to_chat_id=-1001112223334,
    )

    with caplog.at_level(logging.ERROR):
        await dp.feed_update(
            bot,
            message_update(
                update_id=next(_update_ids),
                chat_id=USER_ID,
                text="hi",
                reply_to_message=bot_message(
                    message_id=11, chat_id=USER_ID, text=t("ru", "feedback_prompt")
                ),
            ),
        )

    errors = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert any("-1001112223334" in m and "FEEDBACK_CHAT_ID" in m for m in errors), errors
    await bot.session.close()


@pytest.fixture
def break_commit_of_thread(monkeypatch):
    """Make the commit that stores the routing row for `chat_id` fail the way
    a lost connection does: the DB transaction is aborted under the session."""
    real_commit = AsyncSession.commit
    broken: set[int] = set()
    inserted: list[int] = []

    def on_insert(mapper, connection, row):
        inserted.append(row.chat_id)

    async def commit(self):
        if any(chat_id in broken for chat_id in inserted):
            broken.clear()
            await self.execute(sql_text("SELECT 1/0"))
        inserted.clear()
        return await real_commit(self)

    event.listen(SupportThread, "after_insert", on_insert)
    monkeypatch.setattr(AsyncSession, "commit", commit)
    yield broken
    event.remove(SupportThread, "after_insert", on_insert)


async def test_a_failed_routing_commit_on_the_feedback_post_still_thanks_the_user(
    db_session, bot, dp, feedback_chat_id, break_commit_of_thread
):
    await _seed_user(db_session)
    break_commit_of_thread.add(GROUP_ID)

    await _user_feedback(dp, bot)

    post, thanks = _sent(bot)
    assert post.chat_id == GROUP_ID
    assert (thanks.chat_id, thanks.text) == (USER_ID, t("ru", "feedback_thanks"))
    await bot.session.close()


async def test_a_failed_routing_commit_on_the_dm_answer_leaves_the_session_usable(
    db_session, bot, dp, feedback_chat_id, break_commit_of_thread
):
    await _seed_user(db_session)
    post_id = await _user_feedback(dp, bot)
    break_commit_of_thread.add(USER_ID)

    await _admin_reply(dp, bot, to_message_id=post_id, to_text="-", text="first", message_id=500)

    receipt = _sent(bot)[-1]
    assert receipt.text.startswith("✅")
    # the receipt was still recorded after the failed commit: a Reply to it routes
    before = len(_sent(bot))
    await _admin_reply(
        dp,
        bot,
        to_message_id=_message_id_of(bot, receipt),
        to_text="-",
        text="more",
        message_id=501,
    )
    dm, _ = _new_sent(bot, before)
    assert dm.chat_id == USER_ID
    await bot.session.close()


async def test_a_failed_routing_commit_on_a_user_reply_still_confirms(
    db_session, bot, dp, feedback_chat_id, break_commit_of_thread
):
    answer_id = await _answered_user(dp, bot, db_session)
    break_commit_of_thread.add(GROUP_ID)
    before = len(_sent(bot))

    await _user_message(dp, bot, "still here", reply_to=_dm_from_bot(bot, answer_id))

    post, confirmation = _new_sent(bot, before)
    assert post.chat_id == GROUP_ID
    assert (confirmation.chat_id, confirmation.text) == (USER_ID, t("ru", "support_reply_sent"))
    await bot.session.close()


async def test_admin_group_migration_notice_logs_the_new_chat_id(
    db_session, bot, dp, feedback_chat_id, caplog
):
    update = Update.model_validate(
        {
            "update_id": next(_update_ids),
            "message": {
                "message_id": 900,
                "date": 0,
                "chat": {"id": GROUP_ID, "type": "group"},
                "from": {"id": ADMIN_ID, "is_bot": False, "first_name": "Admin"},
                "migrate_to_chat_id": -1001112223334,
            },
        }
    )

    with caplog.at_level(logging.ERROR):
        await dp.feed_update(bot, update)

    errors = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert any("-1001112223334" in m and "FEEDBACK_CHAT_ID" in m for m in errors), errors
    assert _sent(bot) == []
    await bot.session.close()
