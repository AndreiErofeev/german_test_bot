"""Settings validation."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from backend.core.config import Settings


@pytest.mark.parametrize("value", ["123456", "0"])
def test_feedback_chat_id_must_be_a_group_id(value):
    with pytest.raises(ValidationError, match="FEEDBACK_CHAT_ID must be a group id"):
        Settings(_env_file=None, feedback_chat_id=value)


@pytest.mark.parametrize(("value", "expected"), [("-1001234567890", -1001234567890), ("", None)])
def test_feedback_chat_id_accepts_a_group_id_or_nothing(value, expected):
    assert Settings(_env_file=None, feedback_chat_id=value).feedback_chat_id == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [(None, None), ("", None), ("  ", None), ("900000001", 900000001), (900000001, 900000001)],
)
def test_admin_user_id_empty_means_off(value, expected):
    assert Settings(_env_file=None, admin_user_id=value).admin_user_id == expected
