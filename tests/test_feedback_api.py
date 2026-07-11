"""POST /api/feedback (issue #12): the authed Mini App feedback form.
Exercises the full stack (initData auth dependency + backend.core.feedback)
through the ASGI TestClient, mirroring tests/test_dashboard_api.py.
"""

from __future__ import annotations

import logging

import pytest
from aiogram.methods import SendMessage
from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.models import Feedback, User
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data
from tests.telegram_fakes import make_bot


@pytest.fixture
def fake_bot_token(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", FAKE_BOT_TOKEN)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def feedback_chat_id(monkeypatch):
    monkeypatch.setenv("FEEDBACK_CHAT_ID", "-1009999999999")
    get_settings.cache_clear()
    yield -1009999999999
    get_settings.cache_clear()


def _override_session(app, db_sessionmaker):
    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override


async def test_feedback_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.post("/api/feedback", json={"text": "hello"})

    assert response.status_code == 401


async def test_feedback_rejects_empty_text(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=111222333)

    response = await client.post(
        "/api/feedback",
        json={"text": "   "},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


async def test_feedback_rejects_text_over_2000_chars(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=111222333)

    response = await client.post(
        "/api/feedback",
        json={"text": "x" * 2001},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


async def test_feedback_rejects_context_over_100_chars(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=111222333)

    response = await client.post(
        "/api/feedback",
        json={"text": "hello", "context": "x" * 101},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


async def test_feedback_stores_row_without_bot_configured(
    app, client, db_session, db_sessionmaker, fake_bot_token, caplog
):
    """No lifespan run in this test client, so app.state.bot is unset -
    the route must fall back to store-only + log rather than crash
    (controller resolution #3)."""
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=444555666, first_name="Maria")

    with caplog.at_level(logging.INFO, logger="backend.core.feedback"):
        response = await client.post(
            "/api/feedback",
            json={"text": "Great app!", "context": "miniapp:dashboard"},
            headers={"Authorization": f"tma {init_data}"},
        )

    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert "not posted to admin group" in caplog.text

    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert len(rows) == 1
    assert rows[0].text == "Great app!"
    assert rows[0].context == "miniapp:dashboard"

    user_result = await db_session.execute(
        select(User).where(User.tg_user_id == 444555666)
    )
    user = user_result.scalar_one()
    assert rows[0].user_id == user.id


async def test_feedback_posts_to_admin_group_when_bot_and_chat_id_configured(
    app, client, db_session, db_sessionmaker, fake_bot_token, feedback_chat_id
):
    _override_session(app, db_sessionmaker)
    bot = make_bot()
    app.state.bot = bot
    init_data = build_init_data(user_id=777888999, first_name="Maria")

    response = await client.post(
        "/api/feedback",
        json={"text": "Needs a dark mode", "context": "miniapp:dashboard"},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    group_posts = [c for c in sent if c.chat_id == feedback_chat_id]
    assert len(group_posts) == 1
    assert "💬 Feedback" in group_posts[0].text
    assert "Needs a dark mode" in group_posts[0].text
    assert "Context: miniapp:dashboard" in group_posts[0].text
    assert "Maria" in group_posts[0].text
    await bot.session.close()


async def test_feedback_context_optional(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=222333444)

    response = await client.post(
        "/api/feedback",
        json={"text": "no context here"},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    rows = (await db_session.execute(select(Feedback))).scalars().all()
    assert rows[0].context is None
