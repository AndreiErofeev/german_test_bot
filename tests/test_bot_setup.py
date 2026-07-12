"""backend.bot.setup.set_webapp_menu_button: chat menu button wiring for the
Mini App (issue #10). The actual tap-to-open is a live check (batched for
the owner); this covers that the right Bot API call is made.
"""

from __future__ import annotations

from aiogram.methods import SetChatMenuButton, SetMyCommands
from aiogram.types import MenuButtonWebApp

from backend.bot.setup import WEBAPP_MENU_BUTTON_TEXT, set_bot_commands, set_webapp_menu_button
from backend.core.i18n import BOT_COMMANDS, t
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
