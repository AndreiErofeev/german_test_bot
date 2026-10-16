"""`/delete_me` (issue #13, design §6): localized Yes/No confirmation; Yes
deletes the user row and, via the DB-level ON DELETE CASCADE on every
user_id FK, all their attempts/srs_state/exam_sessions/feedback rows; No
leaves everything untouched. A deleted user who talks to the bot again gets
fresh onboarding (the normal get_or_create_user bare-row path).
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from aiogram.methods import AnswerCallbackQuery, EditMessageText, SendMessage
from sqlalchemy import select

from backend.bot.setup import build_dispatcher
from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.i18n import CHOOSE_UI_LANG_PROMPT, t
from backend.core.models import Attempt, ExamSession, Feedback, Question, SrsState, User
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data
from tests.telegram_fakes import (
    FAKE_BOT_USERNAME,
    callback_update,
    make_bot,
    message_update,
    start_update,
)

TG_USER_ID = 4242


async def _seed_user_with_all_row_types(db_session) -> User:
    """One row in every user-owned table, so the cascade test proves the
    full acceptance-criterion list: users, srs_state, attempts,
    exam_sessions, feedback.
    """
    user = User(tg_user_id=TG_USER_ID, ui_lang="en", translation_lang="none", bundesland="BY")
    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Frage?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    db_session.add_all([user, question])
    await db_session.commit()
    await db_session.refresh(user)
    await db_session.refresh(question)

    db_session.add_all(
        [
            Attempt(
                user_id=user.id,
                question_id=question.id,
                mode="practice",
                chosen_option=0,
                is_correct=True,
            ),
            SrsState(user_id=user.id, question_id=question.id, due_at=datetime.now(tz=UTC)),
            ExamSession(
                user_id=user.id,
                bundesland="BY",
                question_ids=[question.id],
                answers={},
            ),
            Feedback(user_id=user.id, text="great bot", context="bot"),
        ]
    )
    await db_session.commit()
    return user


async def _count_all_user_rows(db_session) -> dict[str, int]:
    counts = {}
    for name, model in (
        ("users", User),
        ("attempts", Attempt),
        ("srs_state", SrsState),
        ("exam_sessions", ExamSession),
        ("feedback", Feedback),
    ):
        rows = (await db_session.execute(select(model))).scalars().all()
        counts[name] = len(rows)
    return counts


async def test_delete_me_asks_localized_yes_no_confirmation(db_session, db_sessionmaker):
    await _seed_user_with_all_row_types(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/delete_me"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t("en", "delete_confirm_prompt")
    buttons = [btn for row in sent[0].reply_markup.inline_keyboard for btn in row]
    assert [(b.text, b.callback_data) for b in buttons] == [
        (t("en", "yes"), "delme:yes"),
        (t("en", "no"), "delme:no"),
    ]
    await bot.session.close()


async def test_delete_me_yes_removes_all_user_rows(db_session, db_sessionmaker):
    await _seed_user_with_all_row_types(db_session)
    assert await _count_all_user_rows(db_session) == {
        "users": 1,
        "attempts": 1,
        "srs_state": 1,
        "exam_sessions": 1,
        "feedback": 1,
    }
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=TG_USER_ID,
            message_id=10,
            data="delme:yes",
            text=t("en", "delete_confirm_prompt"),
        ),
    )

    assert await _count_all_user_rows(db_session) == {
        "users": 0,
        "attempts": 0,
        "srs_state": 0,
        "exam_sessions": 0,
        "feedback": 0,
    }
    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[0].text == t("en", "delete_done")
    await bot.session.close()


async def test_delete_me_yes_removes_a_mini_app_only_user(db_session, db_sessionmaker):
    # Review finding: the Mini App creates a bare row (no ui_lang); the
    # known-user middleware treated it as unknown, so Yes deleted nothing.
    user = User(tg_user_id=TG_USER_ID)
    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Frage?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    db_session.add_all([user, question])
    await db_session.commit()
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

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=TG_USER_ID,
            message_id=10,
            data="delme:yes",
            text=t(None, "delete_confirm_prompt"),
        ),
    )

    counts = await _count_all_user_rows(db_session)
    assert counts["users"] == 0
    assert counts["attempts"] == 0
    await bot.session.close()


async def test_delete_me_no_keeps_everything(db_session, db_sessionmaker):
    await _seed_user_with_all_row_types(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=TG_USER_ID,
            message_id=10,
            data="delme:no",
            text=t("en", "delete_confirm_prompt"),
        ),
    )

    counts = await _count_all_user_rows(db_session)
    assert counts["users"] == 1
    assert counts["feedback"] == 1
    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert edits[0].text == t("en", "delete_cancelled")
    await bot.session.close()


async def test_deleted_user_gets_fresh_onboarding_on_next_start(db_session, db_sessionmaker):
    await _seed_user_with_all_row_types(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=TG_USER_ID,
            message_id=10,
            data="delme:yes",
            text=t("en", "delete_confirm_prompt"),
        ),
    )
    await dp.feed_update(bot, start_update(update_id=2, chat_id=TG_USER_ID))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    # Fresh onboarding = step 1 (UI language), not the welcome-back prompt.
    assert sent[-1].text == f"{t('en', 'welcome_new')}\n\n{CHOOSE_UI_LANG_PROMPT}"
    await bot.session.close()


async def test_duplicate_yes_tap_deletes_once_without_crash(db_session, db_sessionmaker):
    """Redelivered/double-tapped Yes: the second callback's user lookup
    misses (row already deleted), so the handler just acks - it must not
    crash and must not resurrect a user row."""
    await _seed_user_with_all_row_types(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    def tap(uid: int):
        return callback_update(
            update_id=uid,
            chat_id=TG_USER_ID,
            message_id=10,
            data="delme:yes",
            text=t("en", "delete_confirm_prompt"),
        )

    await dp.feed_update(bot, tap(1))
    await dp.feed_update(bot, tap(2))

    assert await _count_all_user_rows(db_session) == {
        "users": 0,
        "attempts": 0,
        "srs_state": 0,
        "exam_sessions": 0,
        "feedback": 0,
    }
    await bot.session.close()


async def test_old_buttons_after_delete_do_not_recreate_the_user(db_session, db_sessionmaker):
    """QA 2026-10-02 #4: after /delete_me, an old Next/answer/Why/reminder
    button must not bring back a user row or serve a question - the tap only
    gets a "send /start" toast."""
    await _seed_user_with_all_row_types(db_session)
    question_id = (await db_session.scalar(select(Question.id)))
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, callback_update(update_id=1, chat_id=TG_USER_ID, message_id=50, data="delme:yes")
    )
    old_taps = ["next", f"ans:{question_id}:1:0123", f"why:{question_id}", "stop", "rem:set:8"]
    for i, data in enumerate(old_taps, start=2):
        await dp.feed_update(
            bot,
            callback_update(update_id=i, chat_id=TG_USER_ID, message_id=60, data=data, text="x"),
        )

    assert (await _count_all_user_rows(db_session))["users"] == 0
    assert not [c for c in bot.session.calls if isinstance(c, SendMessage)]
    toasts = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)][1:]
    assert len(toasts) == len(old_taps)
    assert all(c.text == t("en", "needs_onboarding") for c in toasts)


async def test_old_ui_language_button_after_delete_still_starts_onboarding(
    db_session, db_sessionmaker
):
    """The UI-language step IS onboarding step 1 (same as /start), so it may
    create the bare row again."""
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, callback_update(update_id=1, chat_id=TG_USER_ID, message_id=60, data="onb:ui:en")
    )

    user = await db_session.scalar(select(User).where(User.tg_user_id == TG_USER_ID))
    assert user is not None and user.ui_lang == "en"


async def test_mini_app_after_delete_sees_a_fresh_user_with_no_old_data(
    app, client, db_session, db_sessionmaker, monkeypatch
):
    """G1 review: opening the Mini App from an old button after /delete_me.
    The API creates a bare row (every route needs a `User`, same as for a
    first-time Mini App user), but no old data comes back, the dashboard is
    the never-onboarded state, and /start still begins at step 1."""
    monkeypatch.setenv("BOT_TOKEN", FAKE_BOT_TOKEN)
    get_settings.cache_clear()

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override
    await _seed_user_with_all_row_types(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=TG_USER_ID,
            message_id=10,
            data="delme:yes",
            text=t("en", "delete_confirm_prompt"),
        ),
    )

    response = await client.get(
        "/api/me/dashboard",
        headers={"Authorization": f"tma {build_init_data(user_id=TG_USER_ID)}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ui_lang"] is None
    assert body["bundesland"] is None
    assert body["has_attempts"] is False
    assert body["streak_days"] == 0
    assert body["weakest_questions"] == []
    assert await _count_all_user_rows(db_session) == {
        "users": 1,
        "attempts": 0,
        "srs_state": 0,
        "exam_sessions": 0,
        "feedback": 0,
    }
    user = await db_session.scalar(select(User).where(User.tg_user_id == TG_USER_ID))
    assert (user.ui_lang, user.translation_lang, user.bundesland) == (None, None, None)

    # The bare row must not revive old bot buttons (QA #4 again, via the API).
    question_id = await db_session.scalar(select(Question.id))
    old_taps = ["next", f"ans:{question_id}:1:0123", f"why:{question_id}", "rem:set:8"]
    for i, data in enumerate(old_taps, start=2):
        await dp.feed_update(
            bot,
            callback_update(update_id=i, chat_id=TG_USER_ID, message_id=60, data=data, text="x"),
        )
    assert not [c for c in bot.session.calls if isinstance(c, SendMessage)]
    toasts = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)][1:]
    assert [c.text for c in toasts] == [t("en", "needs_onboarding")] * len(old_taps)
    assert (await _count_all_user_rows(db_session))["attempts"] == 0

    await dp.feed_update(bot, start_update(update_id=10, chat_id=TG_USER_ID))
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[-1].text == f"{t('en', 'welcome_new')}\n\n{CHOOSE_UI_LANG_PROMPT}"
    await bot.session.close()
    get_settings.cache_clear()


# Commands answer "finish /start" for a user with no row or no
# UI language, and create no data.
GATED_COMMANDS = ["stats", "translations", "reminder", "land", "language", "exam", "feedback"]


@pytest.mark.parametrize("command", GATED_COMMANDS)
@pytest.mark.parametrize("bare_row", [False, True], ids=["no_row", "bare_row"])
async def test_command_for_a_user_without_ui_language_says_finish_start(
    db_session, db_sessionmaker, command, bare_row
):
    if bare_row:
        db_session.add(User(tg_user_id=TG_USER_ID))
        await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(
            update_id=1, chat_id=TG_USER_ID, text=f"/{command}", language_code="ru"
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert [c.text for c in sent] == [t("ru", "needs_onboarding")]
    assert sent[0].reply_markup is None
    users = (await db_session.execute(select(User))).scalars().all()
    assert len(users) == (1 if bare_row else 0)
    if bare_row:
        assert (users[0].ui_lang, users[0].translation_lang, users[0].bundesland) == (
            None,
            None,
            None,
        )
        assert users[0].show_translations is True  # /translations did not toggle
    await bot.session.close()


async def test_command_toast_and_message_use_the_same_language_for_a_deleted_user(
    db_session, db_sessionmaker
):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(update_id=1, chat_id=TG_USER_ID, text="/stats", language_code="tr"),
    )
    await dp.feed_update(
        bot,
        callback_update(
            update_id=2, chat_id=TG_USER_ID, message_id=60, data="next", text="x",
            language_code="tr",
        ),
    )

    message = [c for c in bot.session.calls if isinstance(c, SendMessage)][0]
    toast = [c for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)][0]
    assert message.text == toast.text == t("tr", "needs_onboarding")
    await bot.session.close()


async def test_delete_me_for_a_bare_row_user_uses_the_client_language(
    db_session, db_sessionmaker
):
    db_session.add(User(tg_user_id=TG_USER_ID))
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(update_id=1, chat_id=TG_USER_ID, text="/delete_me", language_code="ru"),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert [c.text for c in sent] == [t("ru", "delete_confirm_prompt")]
    buttons = [(b.text, b.callback_data) for b in sent[0].reply_markup.inline_keyboard[0]]
    assert buttons == [(t("ru", "yes"), "delme:yes"), (t("ru", "no"), "delme:no")]
    await bot.session.close()


async def test_delete_me_command_creates_no_row_for_an_unknown_user(db_session, db_sessionmaker):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/delete_me")
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert [c.text for c in sent] == [t("en", "delete_confirm_prompt")]
    assert (await db_session.execute(select(User))).scalars().all() == []
    await bot.session.close()


async def test_delete_me_no_works_for_a_bare_row_user(db_session, db_sessionmaker):
    db_session.add(User(tg_user_id=TG_USER_ID))
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        callback_update(
            update_id=1,
            chat_id=TG_USER_ID,
            message_id=50,
            data="delme:no",
            text="x",
            language_code="en",
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert [c.text for c in edits] == [t("en", "delete_cancelled")]
    toasts = [c.text for c in bot.session.calls if isinstance(c, AnswerCallbackQuery)]
    assert t("en", "needs_onboarding") not in toasts
    assert len((await db_session.execute(select(User))).scalars().all()) == 1
    await bot.session.close()


async def test_delete_me_then_no_for_an_unknown_user_cancels_and_creates_no_row(
    db_session, db_sessionmaker
):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(
        bot,
        message_update(update_id=1, chat_id=TG_USER_ID, text="/delete_me", language_code="tr"),
    )

    await dp.feed_update(
        bot,
        callback_update(
            update_id=2,
            chat_id=TG_USER_ID,
            message_id=50,
            data="delme:no",
            text="x",
            language_code="tr",
        ),
    )

    edits = [c for c in bot.session.calls if isinstance(c, EditMessageText)]
    assert [c.text for c in edits] == [t("tr", "delete_cancelled")]
    assert (await db_session.execute(select(User))).scalars().all() == []
    await bot.session.close()


async def test_command_addressed_to_another_bot_is_left_alone(db_sessionmaker):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/stats@SomeOtherBot")
    )

    assert not [c for c in bot.session.calls if isinstance(c, SendMessage)]
    await bot.session.close()


async def test_command_addressed_to_this_bot_is_gated_case_insensitively(db_sessionmaker):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(
            update_id=1, chat_id=TG_USER_ID, text=f"/stats@{FAKE_BOT_USERNAME.upper()}"
        ),
    )

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert [c.text for c in sent] == [t("en", "needs_onboarding")]
    await bot.session.close()


async def test_wrong_case_command_is_not_gated(db_sessionmaker):
    """The Command filter is case-sensitive: "/Stats" is no command of ours."""
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/Stats"))

    assert not [c for c in bot.session.calls if isinstance(c, SendMessage)]
    await bot.session.close()


async def test_gate_does_not_answer_in_group_chats(db_sessionmaker):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(
        bot,
        message_update(
            update_id=1, chat_id=TG_USER_ID, text="/stats", chat_type="supergroup"
        ),
    )

    assert t("en", "needs_onboarding") not in [
        c.text for c in bot.session.calls if isinstance(c, SendMessage)
    ]
    await bot.session.close()

