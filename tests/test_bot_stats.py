"""`/stats` command (issue #13, design §6): compact localized readiness /
streak / due-count text + an "Open dashboard" web_app button when WEBAPP_URL
is configured.

The acceptance criterion is "/stats matches dashboard numbers": the
must-match test below drives the real GET /api/me/dashboard route and the
real /stats handler against the same seeded data and asserts the numbers in
the message are exactly the payload's.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from aiogram.methods import SendMessage
from sqlalchemy import select

from backend.bot.setup import build_dispatcher
from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.i18n import t
from backend.core.models import Attempt, Question, SrsState, User
from backend.core.readiness import compute_readiness
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data
from tests.telegram_fakes import make_bot, message_update

TG_USER_ID = 424242


@pytest.fixture
def fake_bot_token(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", FAKE_BOT_TOKEN)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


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


async def _seed_user_with_history(db_session) -> User:
    """A user with a mixed history: 2 pool questions, one due SRS row, a few
    attempts (some wrong) so readiness/streak/due are all non-trivial.
    """
    user = User(tg_user_id=TG_USER_ID, ui_lang="en", translation_lang="none", bundesland="BY")
    db_session.add(user)
    questions = [
        Question(
            catalog_number=n,
            scope="general",
            text_de=f"Frage {n}?",
            options=["A", "B", "C", "D"],
            correct_index=0,
            catalog_version="test",
        )
        for n in (1, 2)
    ]
    db_session.add_all(questions)
    await db_session.commit()
    for q in questions:
        await db_session.refresh(q)
    await db_session.refresh(user)

    now = datetime.now(tz=UTC)
    db_session.add_all(
        [
            SrsState(
                user_id=user.id,
                question_id=questions[0].id,
                due_at=now - timedelta(hours=1),  # due
            ),
            Attempt(
                user_id=user.id,
                question_id=questions[0].id,
                mode="practice",
                chosen_option=0,
                is_correct=True,
            ),
            Attempt(
                user_id=user.id,
                question_id=questions[0].id,
                mode="practice",
                chosen_option=1,
                is_correct=False,
            ),
        ]
    )
    await db_session.commit()
    return user


def _override_session(app, db_sessionmaker):
    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override


async def test_stats_matches_dashboard_payload_numbers(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    """Acceptance criterion: the numbers /stats shows are the numbers the
    Mini App dashboard route serves, for the same user and data."""
    _override_session(app, db_sessionmaker)
    await _seed_user_with_history(db_session)

    init_data = build_init_data(user_id=TG_USER_ID)
    response = await client.get(
        "/api/me/dashboard", headers={"Authorization": f"tma {init_data}"}
    )
    assert response.status_code == 200
    payload = response.json()

    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)
    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/stats"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == t("en", "stats_text").format(
        readiness=round(payload["readiness"] * 100),
        streak=payload["streak_days"],
        due=payload["due_count"],
    )
    # The seed makes these non-trivial, so the equality above is meaningful.
    assert payload["due_count"] == 1
    assert payload["streak_days"] == 1
    await bot.session.close()


async def test_stats_with_webapp_url_has_open_dashboard_web_app_button(
    db_session, db_sessionmaker, webapp_url
):
    await _seed_user_with_history(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/stats"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    buttons = [btn for row in sent[0].reply_markup.inline_keyboard for btn in row]
    assert len(buttons) == 1
    assert buttons[0].text == t("en", "open_dashboard")
    assert buttons[0].web_app.url == webapp_url
    await bot.session.close()


async def test_stats_without_webapp_url_has_no_button(db_session, db_sessionmaker, no_webapp_url):
    await _seed_user_with_history(db_session)
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=TG_USER_ID, text="/stats"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[0].reply_markup is None
    await bot.session.close()


async def test_stats_is_localized_and_works_for_a_fresh_user(db_sessionmaker, no_webapp_url):
    """A brand-new user (no onboarding, no history) still gets a valid
    /stats reply - German fallback, all-zero numbers."""
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=99, text="/stats"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text.startswith("📊")
    assert t("de", "stats_text").split("{")[0] in sent[0].text
    await bot.session.close()


async def test_stats_localized_reply_uses_users_ui_lang(db_session, db_sessionmaker, no_webapp_url):
    user = User(tg_user_id=77, ui_lang="ru", translation_lang="none", bundesland="BY")
    db_session.add(user)
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=77, text="/stats"))

    # Empty pool, no attempts: coverage = accuracy = 0.
    expected_readiness = round(compute_readiness(coverage=0.0, recent_accuracy=0.0) * 100)
    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert sent[0].text == t("ru", "stats_text").format(
        readiness=expected_readiness, streak=0, due=0
    )
    await bot.session.close()


async def test_fresh_user_stats_creates_bare_user_row(db_session, db_sessionmaker, no_webapp_url):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=55, text="/stats"))

    result = await db_session.execute(select(User).where(User.tg_user_id == 55))
    assert result.scalar_one_or_none() is not None
    await bot.session.close()
