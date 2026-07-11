"""Mini App auth dependency (issue #10, design §4).

The Mini App sends Telegram `initData` on every API call as
`Authorization: tma <initData>`. `get_current_user` validates the HMAC
signature server-side (via aiogram's `safe_parse_webapp_init_data`, which
wraps the documented Telegram algorithm — not hand-rolled here), rejects
stale data, and resolves/creates the app `User` row from the parsed
Telegram user id.

See tests/test_miniapp_auth.py for HMAC vectors built independently of
aiogram's implementation, against a fixed fake bot token.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from aiogram.utils.web_app import WebAppInitData, WebAppUser, safe_parse_webapp_init_data
from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.models import User
from backend.core.users import get_or_create_user

# Telegram doesn't expire initData itself; reject stale sessions ourselves to
# limit replay of a captured Authorization header.
INIT_DATA_MAX_AGE = timedelta(hours=24)


def _extract_init_data(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("tma "):
        raise HTTPException(status_code=401, detail="missing or malformed Authorization header")
    init_data = authorization.removeprefix("tma ").strip()
    if not init_data:
        raise HTTPException(status_code=401, detail="missing or malformed Authorization header")
    return init_data


async def _validated_init_data(authorization: str | None) -> WebAppInitData:
    settings = get_settings()
    if not settings.bot_token:
        raise HTTPException(status_code=503, detail="bot not configured")

    init_data = _extract_init_data(authorization)

    try:
        parsed = safe_parse_webapp_init_data(settings.bot_token, init_data)
    except ValueError:
        raise HTTPException(status_code=401, detail="invalid initData signature") from None

    if parsed.user is None:
        raise HTTPException(status_code=401, detail="initData missing user")

    age = datetime.now(tz=UTC) - parsed.auth_date
    if age > INIT_DATA_MAX_AGE:
        raise HTTPException(status_code=401, detail="initData expired")

    return parsed


async def get_current_user(
    authorization: str | None = Header(default=None),
    session: AsyncSession = Depends(get_session),
) -> User:
    parsed = await _validated_init_data(authorization)
    return await get_or_create_user(session, parsed.user.id)


async def get_current_telegram_user(
    authorization: str | None = Header(default=None),
) -> WebAppUser:
    """The raw Telegram identity from initData (first_name/username/…),
    for callers that need it alongside — or instead of — the resolved app
    `User` row (issue #12's admin-group post needs the live Telegram name,
    which isn't stored on `User`)."""
    parsed = await _validated_init_data(authorization)
    return parsed.user
