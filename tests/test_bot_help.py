"""`/help` command (issue #17, UX review F1): a localized one-line summary of
what the bot does plus the full command list, built from the same per-command
descriptions used for the Telegram command menu (backend.core.i18n) - one
source of truth, so the menu and /help can't drift apart.
"""

from __future__ import annotations

import pytest
from aiogram.methods import SendMessage

from backend.bot.setup import build_dispatcher
from backend.core.i18n import BOT_COMMANDS, UI_LANGS, t
from backend.core.models import User
from tests.telegram_fakes import make_bot, message_update


@pytest.mark.parametrize("lang", UI_LANGS)
async def test_help_replies_localized_with_full_command_list(lang, db_session, db_sessionmaker):
    user = User(tg_user_id=42, ui_lang=lang, translation_lang="none", bundesland="BY")
    db_session.add(user)
    await db_session.commit()
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=42, text="/help"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    text = sent[0].text
    assert t(lang, "help_intro") in text
    for cmd in BOT_COMMANDS:
        assert f"/{cmd}" in text
        assert t(lang, f"cmd_{cmd}_desc") in text
    assert "/timetravel" not in text
    await bot.session.close()


async def test_help_falls_back_to_german_for_a_fresh_user(db_sessionmaker):
    bot = make_bot()
    dp = build_dispatcher(sessionmaker=db_sessionmaker)

    await dp.feed_update(bot, message_update(update_id=1, chat_id=99, text="/help"))

    sent = [c for c in bot.session.calls if isinstance(c, SendMessage)]
    assert len(sent) == 1
    assert t("de", "help_intro") in sent[0].text
    await bot.session.close()
