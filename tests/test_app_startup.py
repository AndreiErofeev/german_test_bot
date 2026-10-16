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
from aiogram.methods import (
    GetWebhookInfo,
    SetChatMenuButton,
    SetMyCommands,
    SetMyDescription,
    SetMyShortDescription,
    SetWebhook,
)
from pydantic import ValidationError

from backend.api.main import build_dispatcher, create_app, lifespan
from backend.core.config import get_settings
from tests.telegram_fakes import make_bot

REPO_ROOT = Path(__file__).resolve().parents[1]


def _shipped_placeholder_token() -> str:
    env_example = (REPO_ROOT / ".env.example").read_text()
    match = re.search(r"^BOT_TOKEN=(.*)$", env_example, flags=re.MULTILINE)
    assert match, ".env.example must define BOT_TOKEN"
    return match.group(1).strip()


@pytest.fixture
def fresh_settings(monkeypatch):
    # Prod refuses the shipped webhook secret (issue #2); pin both webhook
    # settings so a developer's local .env can't leak into these tests.
    monkeypatch.setenv("WEBHOOK_SECRET", "test-webhook-secret")
    monkeypatch.setenv("WEBHOOK_URL", "")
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
    monkeypatch.setattr("backend.api.main.build_bot", lambda token, api_base: fake_bot)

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
    monkeypatch.setattr("backend.api.main.build_bot", lambda token, api_base: fake_bot)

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
    monkeypatch.setattr("backend.api.main.build_bot", lambda token, api_base: fake_bot)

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
    monkeypatch.setattr("backend.api.main.build_bot", lambda token, api_base: fake_bot)
    monkeypatch.setattr(
        "backend.api.main.set_bot_commands", AsyncMock(side_effect=RuntimeError("boom"))
    )

    app = create_app()
    with caplog.at_level(logging.WARNING, logger="backend.api"):
        async with lifespan(app):
            assert app.state.bot is fake_bot
            assert not app.state.reminder_task.done()

    assert any("command menu" in record.getMessage().lower() for record in caplog.records)


async def test_bot_configured_sets_descriptions_at_startup(monkeypatch, fresh_settings):
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBAPP_URL", "")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token: fake_bot)

    app = create_app()
    async with lifespan(app):
        pass

    assert len([c for c in fake_bot.session.calls if isinstance(c, SetMyDescription)]) == 5
    assert len([c for c in fake_bot.session.calls if isinstance(c, SetMyShortDescription)]) == 5


async def test_description_failure_does_not_break_startup(monkeypatch, caplog, fresh_settings):
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBAPP_URL", "")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token: fake_bot)
    monkeypatch.setattr(
        "backend.api.main.set_bot_descriptions", AsyncMock(side_effect=RuntimeError("boom"))
    )

    app = create_app()
    with caplog.at_level(logging.WARNING, logger="backend.api"):
        async with lifespan(app):
            assert app.state.bot is fake_bot
            assert not app.state.reminder_task.done()

    assert any("description" in record.getMessage().lower() for record in caplog.records)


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
    monkeypatch.setattr("backend.api.main.build_bot", lambda token, api_base: fake_bot)

    app = create_app()
    async with lifespan(app):
        assert app.state.reminder_task is not None
        assert not app.state.reminder_task.done()

    assert app.state.reminder_task.cancelled()


# --- prod webhook / dev polling guard (issue #2) ---------------------------------


async def test_prod_registers_the_webhook_with_its_secret(monkeypatch, fresh_settings):
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBAPP_URL", "")
    monkeypatch.setenv("WEBHOOK_URL", "https://example.com:8443/tg/webhook")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token, api_base: fake_bot)

    async with lifespan(create_app()):
        pass

    calls = [c for c in fake_bot.session.calls if isinstance(c, SetWebhook)]
    assert len(calls) == 1
    assert calls[0].url == "https://example.com:8443/tg/webhook"
    assert calls[0].secret_token == "test-webhook-secret"


async def test_prod_without_webhook_url_registers_no_webhook(monkeypatch, fresh_settings):
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBAPP_URL", "")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token, api_base: fake_bot)

    async with lifespan(create_app()):
        pass

    assert not [c for c in fake_bot.session.calls if isinstance(c, SetWebhook)]


def test_prod_refuses_the_shipped_webhook_secret(monkeypatch, fresh_settings):
    """Anyone who knows the default secret could post forged updates."""
    monkeypatch.setenv("ENV", "prod")
    monkeypatch.setenv("WEBHOOK_SECRET", "dev-secret")

    with pytest.raises(ValidationError, match="WEBHOOK_SECRET"):
        get_settings()


def _dispatcher_with_fake_polling(monkeypatch) -> AsyncMock:
    dispatcher = build_dispatcher()
    start_polling = AsyncMock()
    monkeypatch.setattr(dispatcher, "start_polling", start_polling)
    monkeypatch.setattr("backend.api.main.build_dispatcher", lambda: dispatcher)
    return start_polling


async def test_dev_does_not_poll_a_bot_whose_webhook_is_set(monkeypatch, caplog, fresh_settings):
    """A webhook means prod owns this token; polling it locally would fight
    prod for updates."""
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "dev")
    monkeypatch.setenv("WEBAPP_URL", "")

    fake_bot = make_bot()
    fake_bot.session.webhook_url = "https://example.com:8443/tg/webhook"
    monkeypatch.setattr("backend.api.main.build_bot", lambda token, api_base: fake_bot)
    start_polling = _dispatcher_with_fake_polling(monkeypatch)

    with caplog.at_level(logging.WARNING, logger="backend.api"):
        async with lifespan(create_app()):
            pass

    start_polling.assert_not_called()
    assert any("webhook" in record.getMessage().lower() for record in caplog.records)


async def test_dev_polls_when_no_webhook_is_set(monkeypatch, fresh_settings):
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "dev")
    monkeypatch.setenv("WEBAPP_URL", "")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token, api_base: fake_bot)
    start_polling = _dispatcher_with_fake_polling(monkeypatch)

    async with lifespan(create_app()):
        pass

    assert [c for c in fake_bot.session.calls if isinstance(c, GetWebhookInfo)]
    start_polling.assert_called_once()


async def test_dev_leaves_a_prod_owned_bot_untouched(monkeypatch, caplog, fresh_settings):
    """A dev run with the prod token must not change the prod bot: no menu
    button (a dev WEBAPP_URL there breaks the Mini App for every user), no
    commands or descriptions, no reminders sent from the local database."""
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "dev")
    monkeypatch.setenv("WEBAPP_URL", "https://dev-tunnel.example.com/")

    fake_bot = make_bot()
    fake_bot.session.webhook_url = "https://example.com:8443/tg/webhook"
    monkeypatch.setattr("backend.api.main.build_bot", lambda token: fake_bot)
    start_polling = _dispatcher_with_fake_polling(monkeypatch)

    app = create_app()
    with caplog.at_level(logging.WARNING, logger="backend.api"):
        async with lifespan(app):
            assert app.state.bot is None
            assert app.state.reminder_task is None

    bot_writes = (SetChatMenuButton, SetMyCommands, SetMyDescription, SetMyShortDescription)
    assert not [c for c in fake_bot.session.calls if isinstance(c, bot_writes)]
    start_polling.assert_not_called()
    assert fake_bot.session.closed
    assert any("prod owns" in record.getMessage().lower() for record in caplog.records)


async def test_dev_with_its_own_bot_still_sets_it_up(monkeypatch, fresh_settings):
    monkeypatch.setenv("BOT_TOKEN", "123456:FAKE-TEST-TOKEN-NOT-REAL")
    monkeypatch.setenv("ENV", "dev")
    monkeypatch.setenv("WEBAPP_URL", "https://dev-tunnel.example.com/")

    fake_bot = make_bot()
    monkeypatch.setattr("backend.api.main.build_bot", lambda token: fake_bot)
    _dispatcher_with_fake_polling(monkeypatch)

    app = create_app()
    async with lifespan(app):
        assert app.state.bot is fake_bot
        assert app.state.reminder_task is not None

    calls = [c for c in fake_bot.session.calls if isinstance(c, SetChatMenuButton)]
    assert [c.menu_button.web_app.url for c in calls] == ["https://dev-tunnel.example.com/"]
