"""backend.api.auth.get_current_user: Telegram initData HMAC validation +
user resolution (issue #10, design §4). Vectors are built independently of
aiogram's own HMAC implementation (see tests/miniapp_init_data.py) against a
FIXED FAKE bot token — never the real BOT_TOKEN.
"""

from __future__ import annotations

import time

import pytest
from fastapi import HTTPException

from backend.api.auth import get_current_user
from backend.core.config import get_settings
from backend.core.models import User
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data


@pytest.fixture
def fake_bot_token(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", FAKE_BOT_TOKEN)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


async def test_valid_init_data_resolves_and_creates_user(db_session, fake_bot_token):
    init_data = build_init_data(user_id=555444333)

    user = await get_current_user(authorization=f"tma {init_data}", session=db_session)

    assert isinstance(user, User)
    assert user.tg_user_id == 555444333


async def test_valid_init_data_reuses_existing_user(db_session, fake_bot_token):
    init_data = build_init_data(user_id=555444333)

    first = await get_current_user(authorization=f"tma {init_data}", session=db_session)
    second = await get_current_user(authorization=f"tma {init_data}", session=db_session)

    assert second.id == first.id


async def test_missing_authorization_header_is_401(db_session, fake_bot_token):
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization=None, session=db_session)
    assert exc_info.value.status_code == 401


async def test_malformed_authorization_scheme_is_401(db_session, fake_bot_token):
    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization="Bearer sometoken", session=db_session)
    assert exc_info.value.status_code == 401


async def test_tampered_hash_is_401(db_session, fake_bot_token):
    init_data = build_init_data(user_id=555444333, tamper_hash=True)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization=f"tma {init_data}", session=db_session)
    assert exc_info.value.status_code == 401


async def test_missing_hash_is_401(db_session, fake_bot_token):
    init_data = build_init_data(user_id=555444333, omit_hash=True)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization=f"tma {init_data}", session=db_session)
    assert exc_info.value.status_code == 401


async def test_expired_init_data_is_401(db_session, fake_bot_token):
    stale_auth_date = int(time.time()) - 25 * 3600  # older than INIT_DATA_MAX_AGE (24h)
    init_data = build_init_data(user_id=555444333, auth_date=stale_auth_date)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization=f"tma {init_data}", session=db_session)
    assert exc_info.value.status_code == 401


async def test_signed_with_wrong_token_is_401(db_session, fake_bot_token):
    init_data = build_init_data(user_id=555444333, bot_token="999999:SOME-OTHER-FAKE-TOKEN")

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user(authorization=f"tma {init_data}", session=db_session)
    assert exc_info.value.status_code == 401


async def test_no_bot_token_configured_is_503(db_session, monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "")
    get_settings.cache_clear()
    try:
        init_data = build_init_data(user_id=555444333)
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(authorization=f"tma {init_data}", session=db_session)
        assert exc_info.value.status_code == 503
    finally:
        get_settings.cache_clear()


def test_fake_bot_token_is_not_the_real_one():
    # Guardrail so a future edit can't accidentally wire the real token in.
    assert "PLACEHOLDER" not in FAKE_BOT_TOKEN
    assert FAKE_BOT_TOKEN.startswith("111111:")
