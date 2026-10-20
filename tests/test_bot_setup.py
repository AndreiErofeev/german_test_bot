"""backend.bot.setup.set_webapp_menu_button: chat menu button wiring for the
Mini App (issue #10). The actual tap-to-open is a live check (batched for
the owner); this covers that the right Bot API call is made.
"""

from __future__ import annotations

import logging

from aiogram.methods import (
    SetChatMenuButton,
    SetMyCommands,
    SetMyDescription,
    SetMyShortDescription,
)
from aiogram.types import MenuButtonWebApp

from backend.bot.setup import (
    WEBAPP_MENU_BUTTON_TEXT,
    set_bot_commands,
    set_bot_descriptions,
    set_webapp_menu_button,
)
from backend.core.exam import EXAM_PASS_MARK, EXAM_QUESTION_COUNT
from backend.core.i18n import BOT_COMMANDS, UI_LANGS, t
from tests.telegram_fakes import make_bot


async def test_set_webapp_menu_button_calls_set_chat_menu_button_with_the_url():
    bot = make_bot()

    await set_webapp_menu_button(bot, "https://example.com/miniapp")

    calls = [c for c in bot.session.calls if isinstance(c, SetChatMenuButton)]
    assert len(calls) == 1
    menu_button = calls[0].menu_button
    assert isinstance(menu_button, MenuButtonWebApp)
    assert menu_button.web_app.url == "https://example.com/miniapp"
    assert menu_button.text == WEBAPP_MENU_BUTTON_TEXT


async def test_set_bot_commands_registers_default_german_and_language_scoped_menus():
    """Issue #17: default scope (German) plus one language_code-scoped call
    each for en/ru/tr - four SetMyCommands calls total, same command order
    and each carrying that language's own descriptions."""
    bot = make_bot()

    await set_bot_commands(bot)

    calls = [c for c in bot.session.calls if isinstance(c, SetMyCommands)]
    assert len(calls) == 4
    by_lang_code = {c.language_code: c for c in calls}
    assert set(by_lang_code) == {None, "en", "ru", "tr"}

    for lang_code, call in by_lang_code.items():
        lang = lang_code or "de"
        assert [cmd.command for cmd in call.commands] == BOT_COMMANDS
        assert [cmd.description for cmd in call.commands] == [
            t(lang, f"cmd_{cmd}_desc") for cmd in BOT_COMMANDS
        ]


async def test_set_bot_commands_excludes_timetravel_debug_command():
    bot = make_bot()

    await set_bot_commands(bot)

    calls = [c for c in bot.session.calls if isinstance(c, SetMyCommands)]
    for call in calls:
        assert "timetravel" not in [cmd.command for cmd in call.commands]


async def test_set_bot_commands_excludes_admin_command():
    bot = make_bot()

    await set_bot_commands(bot)

    calls = [c for c in bot.session.calls if isinstance(c, SetMyCommands)]
    assert calls
    for call in calls:
        assert "admin" not in [cmd.command for cmd in call.commands]


async def test_set_bot_descriptions_registers_english_default_and_language_overrides():
    bot = make_bot()

    await set_bot_descriptions(bot)

    for method, key, attr, limit in (
        (SetMyDescription, "bot_description", "description", 512),
        (SetMyShortDescription, "bot_short_description", "short_description", 120),
    ):
        calls = [c for c in bot.session.calls if isinstance(c, method)]
        by_lang_code = {c.language_code: c for c in calls}
        assert len(calls) == 5
        assert set(by_lang_code) == {None, "de", "en", "ru", "tr"}
        for code, call in by_lang_code.items():
            text = getattr(call, attr)
            assert text == t(code or "en", key)
            assert 0 < len(text) <= limit


def test_every_language_has_distinct_descriptions():
    assert len({t(lang, "bot_description") for lang in UI_LANGS}) == len(UI_LANGS)


def test_descriptions_state_the_real_exam_format():
    for lang in UI_LANGS:
        text = t(lang, "bot_description")
        assert str(EXAM_QUESTION_COUNT) in text, lang
        assert str(EXAM_PASS_MARK) in text, lang


def test_welcome_texts_are_safe_for_html_parse_mode():
    for lang in UI_LANGS:
        assert not set("<>&") & set(t(lang, "welcome_new")), lang


async def test_one_failing_description_call_does_not_skip_the_others(monkeypatch, caplog):
    bot = make_bot()
    real = bot.session.make_request
    failed = []

    async def flaky(bot_, method, timeout=None):
        if isinstance(method, SetMyDescription) and method.language_code == "de":
            failed.append(method)
            raise RuntimeError("boom")
        return await real(bot_, method, timeout)

    monkeypatch.setattr(bot.session, "make_request", flaky)

    with caplog.at_level(logging.WARNING):
        await set_bot_descriptions(bot)

    assert len(failed) == 1
    assert len([c for c in bot.session.calls if isinstance(c, SetMyDescription)]) == 4
    assert len([c for c in bot.session.calls if isinstance(c, SetMyShortDescription)]) == 5
    assert any("de" in r.getMessage() and "escription" in r.getMessage() for r in caplog.records)
