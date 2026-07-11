"""backend.bot.setup.set_webapp_menu_button: chat menu button wiring for the
Mini App (issue #10). The actual tap-to-open is a live check (batched for
the owner); this covers that the right Bot API call is made.
"""

from __future__ import annotations

from aiogram.methods import SetChatMenuButton
from aiogram.types import MenuButtonWebApp

from backend.bot.setup import WEBAPP_MENU_BUTTON_TEXT, set_webapp_menu_button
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
