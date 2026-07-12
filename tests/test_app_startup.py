"""The shipped .env.example default must genuinely take the graceful
API-only path: no Bot constructed, no polling, a warning logged.

The token value is read from .env.example itself so this test fails if the
shipped default ever drifts out of sync with the placeholder detection.
"""

import logging
import re
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from aiogram.methods import SetChatMenuButton, SetMyCommands

from backend.api.main import create_app, lifespan
from backend.core.config import get_settings
from tests.telegram_fakes import make_bot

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
            # No bot -> no reminder scheduler either (issue #13): the loop
            # must not run when the bot doesn't run.
            assert app.state.reminder_task is None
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


async def test_webapp_url_configured_sets_menu_button_at_startup(monkeypatch, fresh_settings):
    # ENV=prod so lifespan doesn't also spin up a long-polling task against
    # the fake bot's session (which only implements the methods used here).
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBAPP_URL", "https://example.com/miniapp")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token: fake_bot)

    app = create_app()
    async with lifespan(app):
        assert app.state.bot is fake_bot

    calls = [c for c in fake_bot.session.calls if isinstance(c, SetChatMenuButton)]
    assert len(calls) == 1
    assert calls[0].menu_button.web_app.url == "https://example.com/miniapp"


async def test_no_webapp_url_skips_menu_button_call(monkeypatch, fresh_settings):
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBAPP_URL", "")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token: fake_bot)

    app = create_app()
    async with lifespan(app):
        assert app.state.bot is fake_bot

    calls = [c for c in fake_bot.session.calls if isinstance(c, SetChatMenuButton)]
    assert calls == []


async def test_bot_configured_registers_command_menu_at_startup(monkeypatch, fresh_settings):
    """Issue #17: startup registers the Telegram command menu (default scope
    + en/ru/tr language-scoped overrides) whenever the bot itself runs."""
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBAPP_URL", "")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token: fake_bot)

    app = create_app()
    async with lifespan(app):
        assert app.state.bot is fake_bot

    calls = [c for c in fake_bot.session.calls if isinstance(c, SetMyCommands)]
    assert len(calls) == 4


async def test_command_menu_registration_failure_does_not_break_startup(
    monkeypatch, caplog, fresh_settings
):
    """Acceptance: a failing set_my_commands call must be logged and
    swallowed, not crash startup - mirrors the webapp menu button's
    failure-tolerant style."""
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBAPP_URL", "")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token: fake_bot)
    monkeypatch.setattr(
        "backend.api.main.set_bot_commands", AsyncMock(side_effect=RuntimeError("boom"))
    )

    app = create_app()
    with caplog.at_level(logging.WARNING, logger="backend.api"):
        async with lifespan(app):
            assert app.state.bot is fake_bot
            assert not app.state.reminder_task.done()

    assert any("command menu" in record.getMessage().lower() for record in caplog.records)


async def test_bot_configured_starts_reminder_scheduler_and_stops_it_on_shutdown(
    monkeypatch, fresh_settings
):
    """Issue #13: the reminder loop starts whenever the bot itself does
    (prod webhook mode included, not just dev polling) and is cancelled
    cleanly on shutdown."""
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBAPP_URL", "")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token: fake_bot)

    app = create_app()
    async with lifespan(app):
        assert app.state.reminder_task is not None
        assert not app.state.reminder_task.done()

    assert app.state.reminder_task.cancelled()
