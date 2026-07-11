"""Test-only helper: build Telegram Mini App `initData` query strings using
the algorithm documented at
https://core.telegram.org/bots/webapps#validating-data-received-via-the-web-app,
implemented independently of `aiogram.utils.web_app` so the auth dependency
tests (tests/test_miniapp_auth.py) are a genuine cross-check, not a
tautology against the code under test.

FAKE_BOT_TOKEN is a fixed placeholder used only in tests — never the real
BOT_TOKEN from .env.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

FAKE_BOT_TOKEN = "111111:FAKE-TEST-TOKEN-NOT-A-REAL-BOT-TOKEN"


def _sign(fields: dict[str, str], bot_token: str) -> str:
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret_key = hmac.new(key=b"WebAppData", msg=bot_token.encode(), digestmod=hashlib.sha256)
    return hmac.new(
        key=secret_key.digest(), msg=data_check_string.encode(), digestmod=hashlib.sha256
    ).hexdigest()


def build_init_data(
    *,
    user_id: int = 12345,
    first_name: str = "Test",
    auth_date: int | None = None,
    bot_token: str = FAKE_BOT_TOKEN,
    tamper_hash: bool = False,
    omit_hash: bool = False,
) -> str:
    """Build a raw `initData` query string per Telegram's documented HMAC
    algorithm. `auth_date` defaults to now; pass an old timestamp to build an
    expired vector.
    """
    auth_date = int(time.time()) if auth_date is None else auth_date
    fields = {
        "auth_date": str(auth_date),
        "query_id": "AAFakeQueryId",
        "user": json.dumps({"id": user_id, "first_name": first_name}, separators=(",", ":")),
    }
    hash_value = _sign(fields, bot_token)
    if tamper_hash:
        hash_value = ("0" if hash_value[0] != "0" else "1") + hash_value[1:]

    all_fields = dict(fields)
    if not omit_hash:
        all_fields["hash"] = hash_value
    return urlencode(all_fields)
