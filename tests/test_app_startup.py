"""The shipped .env.example default must genuinely take the graceful
API-only path: no Bot constructed, no polling, a warning logged.

The token value is read from .env.example itself so this test fails if the
shipped default ever drifts out of sync with the placeholder detection.
"""

import logging
import re
from pathlib import Path

import pytest

from backend.api.main import create_app, lifespan
from backend.core.config import get_settings

REPO_ROOT = Path(__file__).resolve().parents[1]


def _shipped_placeholder_token() -> str:
    env_example = (REPO_ROOT / ".env.example").read_text()
    match = re.search(r"^BOT_TOKEN=(.*)$", env_example, flags=re.MULTILINE)
    assert match, ".env.example must define BOT_TOKEN"
    return match.group(1).strip()


@pytest.fixture
def fresh_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


async def _start_and_stop_app(caplog) -> object:
    """Run the real startup/shutdown lifespan; return the app."""
    app = create_app()
    with caplog.at_level(logging.WARNING, logger="backend.api"):
        async with lifespan(app):
            assert app.state.bot is None
    return app


async def test_shipped_placeholder_token_starts_api_only_with_warning(
    monkeypatch, caplog, fresh_settings
):
    monkeypatch.setenv("BOT_TOKEN", _shipped_placeholder_token())

    await _start_and_stop_app(caplog)

    assert any("polling skipped" in record.getMessage() for record in caplog.records)


async def test_empty_token_starts_api_only_with_warning(monkeypatch, caplog, fresh_settings):
    monkeypatch.setenv("BOT_TOKEN", "")

    await _start_and_stop_app(caplog)

    assert any("polling skipped" in record.getMessage() for record in caplog.records)
