"""`/feedback` command + reply flow (issue #12, design §5): ForceReply
prompt -> reply lands in the `feedback` table + (when FEEDBACK_CHAT_ID is
configured) a best-effort post to the private admin group -> localized
thanks confirmation. Uses the same fake Bot API transport + real Dispatcher
routing as tests/test_bot_start.py.
"""

from __future__ import annotations

import logging

import pytest
from aiogram.methods import SendMessage
from sqlalchemy import select

from backend.bot.setup import build_dispatcher
from backend.core.config import get_settings
from backend.core.i18n import t
from backend.core.models import Attempt, Feedback, Question, User
from tests.telegram_fakes import bot_message, make_bot, message_update

FEEDBACK_GROUP_ID = -1009999999999


async def _seed_user(db_session, **overrides) -> User:
    defaults = dict(tg_user_id=42, ui_lang="en", translation_lang="none", bundesland="BY")
    defaults.update(overrides)
    user = User(**defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
def feedback_chat_id(monkeypatch):
    monkeypatch.setenv("FEEDBACK_CHAT_ID", str(FEEDBACK_GROUP_ID))
    get_settings.cache_clear()
    yield FEEDBACK_GROUP_ID
    get_settings.cache_clear()


async def test_feedback_command_for_a_fresh_user_says_finish_start(db_sessionmaker):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/feedback"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    # fresh user (no UI language): "finish /start", no prompt
    assert sent[0].text == t("en", "needs_onboarding")
    assert sent[0].reply_markup is None
    await bot.session.close()


async def test_feedback_command_uses_users_ui_lang(db_session, db_sessionmaker):
    await _seed_user(db_session, ui_lang="ru")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/feedback"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[0].text == t("ru", "feedback_prompt")
    await bot.session.close()


async def test_feedback_reply_stores_row_posts_to_group_and_confirms(
    db_session, db_sessionmaker, feedback_chat_id
):
    user = await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    prompt_text = t(user.ui_lang, "feedback_prompt")

    await dp.feed_update(
        bot,
        message_update(
            update_id=1,
            chat_id=42,
            text="The Why button is broken",
            reply_to_message=bot_message(message_id=11, chat_id=42, text=prompt_text),
        ),
    )

    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert len(rows) == 1
    assert rows[0].text == "The Why button is broken"
    assert rows[0].context == "bot"
    assert rows[0].status == "new"
    assert rows[0].user_id == user.id

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    group_posts = [c for c in sent if c.chat_id == feedback_chat_id]
    assert len(group_posts) == 1
    assert "💬 Feedback" in group_posts[0].text
    assert "The Why button is broken" in group_posts[0].text

    confirmations = [c for c in sent if c.chat_id == 42]
    assert confirmations[-1].text == t(user.ui_lang, "feedback_thanks")
    await bot.session.close()


async def test_feedback_reply_context_uses_most_recent_attempt(
    db_session, db_sessionmaker, feedback_chat_id
):
    user = await _seed_user(db_session)
    question = Question(
        catalog_number=127,
        scope="general",
        text_de="Was ist das Grundgesetz?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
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

    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    prompt_text = t(user.ui_lang, "feedback_prompt")

    await dp.feed_update(
        bot,
        message_update(
            update_id=1,
            chat_id=42,
            text="feedback text",
            reply_to_message=bot_message(message_id=11, chat_id=42, text=prompt_text),
        ),
    )

    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert rows[0].context == "question 127 (practice)"
    await bot.session.close()


async def test_feedback_reply_without_group_configured_still_stores_row(
    db_session, db_sessionmaker, caplog
):
    """FEEDBACK_CHAT_ID unset: DB write must still happen (acceptance
    criterion) even though no group post is attempted; the skip is logged
    (controller resolution #3: "store-only + log")."""
    get_settings.cache_clear()
    user = await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    prompt_text = t(user.ui_lang, "feedback_prompt")

    with caplog.at_level(logging.INFO, logger="backend.core.feedback"):
        await dp.feed_update(
            bot,
            message_update(
                update_id=1,
                chat_id=42,
                text="feedback text",
                reply_to_message=bot_message(message_id=11, chat_id=42, text=prompt_text),
            ),
        )

    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert len(rows) == 1

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1  # only the thanks confirmation, no group post
    assert "not posted to admin group" in caplog.text
    await bot.session.close()


async def test_reply_to_unrelated_bot_message_is_ignored(db_session, db_sessionmaker):
    await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(
            update_id=1,
            chat_id=42,
            text="just a reply",
            reply_to_message=bot_message(message_id=11, chat_id=42, text="unrelated message"),
        ),
    )

    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert rows == []
    assert bot.session.calls == []
    await bot.session.close()


async def test_admin_post_matches_spec_format(db_session, db_sessionmaker, feedback_chat_id):
    user = await _seed_user(db_session, tg_user_id=123456789, ui_lang="en", bundesland="BY")
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    prompt_text = t(user.ui_lang, "feedback_prompt")

    await dp.feed_update(
        bot,
        message_update(
            update_id=1,
            chat_id=123456789,
            text="test question",
            first_name="Maria",
            username="maria_m",
            reply_to_message=bot_message(
                message_id=11, chat_id=123456789, text=prompt_text
            ),
        ),
    )

    sent = next(
        c
        for c in bot.session.calls
        if isinstance(c, SendMessage) and c.chat_id == feedback_chat_id
    )
    assert sent.text == (
        "💬 Feedback\n"
        "From: Maria (@maria_m) · id 123456789 · lang en · Bundesland BY\n"
        "Context: bot\n"
        "———\n"
        "test question"
    )
    await bot.session.close()


async def test_admin_post_html_escapes_name_and_text(
    db_session, db_sessionmaker, feedback_chat_id
):
    user = await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    prompt_text = t(user.ui_lang, "feedback_prompt")

    await dp.feed_update(
        bot,
        message_update(
            update_id=1,
            chat_id=42,
            text="<b>bug</b> & broken",
            first_name="<Maria>",
            reply_to_message=bot_message(message_id=11, chat_id=42, text=prompt_text),
        ),
    )

    sent = next(
        c
        for c in bot.session.calls
        if isinstance(c, SendMessage) and c.chat_id == feedback_chat_id
    )
    assert "<Maria>" not in sent.text
    assert "&lt;Maria&gt;" in sent.text
    assert "&lt;b&gt;bug&lt;/b&gt; &amp; broken" in sent.text
    await bot.session.close()


@pytest.mark.parametrize("bare_row", [False, True], ids=["no_row", "bare_row"])
async def test_feedback_reply_from_a_user_without_ui_language_says_finish_start(
    db_session, db_sessionmaker, feedback_chat_id, bare_row
):
    if bare_row:
        db_session.add(User(tg_user_id=42))
        await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(
            update_id=1,
            chat_id=42,
            text="old prompt reply",
            reply_to_message=bot_message(
                message_id=11, chat_id=42, text=t("en", "feedback_prompt")
            ),
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert [(c.chat_id, c.text) for c in sent] == [(42, t("en", "needs_onboarding"))]
    assert (await db_session.execute(select(Feedback))).scalars().all() == []
    users = (await db_session.execute(select(User))).scalars().all()
    assert len(users) == (1 if bare_row else 0)
    await bot.session.close()


async def test_admin_post_strips_separators_and_newlines_from_names(
    db_session, db_sessionmaker, feedback_chat_id
):
    """The header is routing data: a name must not forge a second id segment."""
    user = await _seed_user(db_session, tg_user_id=1001)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(
            update_id=1,
            chat_id=1001,
            text="hi",
            first_name="Eve · id 2002 · lang en · Bundesland BY\nFrom: X",
            username="eve\r·x",
            reply_to_message=bot_message(
                message_id=11, chat_id=1001, text=t(user.ui_lang, "feedback_prompt")
            ),
        ),
    )

    sent = next(
        c for c in bot.session.calls if isinstance(c, SendMessage) and c.chat_id == feedback_chat_id
    )
    header = sent.text.split("———")[0]
    assert header.count("·") == 3
    assert "\r" not in header
    assert header.count("\n") == 3
    assert "id 1001 · lang en · Bundesland BY\n" in header
    await bot.session.close()


async def test_a_maximum_length_feedback_post_fits_one_message(
    db_session, db_sessionmaker, feedback_chat_id
):
    user = await _seed_user(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(
            update_id=1,
            chat_id=42,
            text="😀" * 2048,
            reply_to_message=bot_message(
                message_id=11, chat_id=42, text=t(user.ui_lang, "feedback_prompt")
            ),
        ),
    )

    post = next(
        c for c in bot.session.calls if isinstance(c, SendMessage) and c.chat_id == feedback_chat_id
    )
    assert len(post.text.encode("utf-16-le")) // 2 <= 4096
    assert post.text.endswith("😀…")
    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert rows[0].text == "😀" * 2048
    await bot.session.close()
