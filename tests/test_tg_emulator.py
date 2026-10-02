"""The local Telegram emulator (scripts/tg_emulator, dev-only) speaks the Bot
API well enough for aiogram: the bot's real client sends to it and gets
Telegram's errors back. No database needed."""

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile, InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.web_app import safe_parse_webapp_init_data
from aiohttp import web

from backend.bot.setup import build_bot
from backend.core.content import CONTENT_DIR
from scripts.tg_emulator.server import DEFAULT_TOKEN, Emulator, create_app


@pytest.fixture
async def emulated():
    emu = Emulator()
    runner = web.AppRunner(create_app(emu))
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 0).start()
    port = runner.addresses[0][1]
    bot = build_bot(DEFAULT_TOKEN, f"http://127.0.0.1:{port}")
    yield emu, bot, emu.user["id"]
    await bot.session.close()
    await runner.cleanup()


def keyboard(data: str = "a") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="A", callback_data=data)]]
    )


async def test_send_and_edit_like_telegram(emulated):
    emu, bot, chat = emulated
    msg = await bot.send_message(chat, "<b>Hi</b> &amp; bye", reply_markup=keyboard())
    assert msg.text == "Hi & bye"
    assert emu.page_state()["chats"][0]["messages"][0]["html"] == "<b>Hi</b> &amp; bye"

    # backend.bot.editing.try_edit relies on this error for duplicate taps.
    with pytest.raises(TelegramBadRequest, match="message is not modified"):
        await bot.edit_message_text(
            "<b>Hi</b> &amp; bye", chat_id=chat, message_id=msg.message_id, reply_markup=keyboard()
        )
    edited = await bot.edit_message_text("Done", chat_id=chat, message_id=msg.message_id)
    assert edited.text == "Done"
    assert edited.reply_markup is None  # an edit without a keyboard removes it


async def test_rejects_what_telegram_rejects(emulated):
    emu, bot, chat = emulated
    with pytest.raises(TelegramBadRequest, match='Unsupported start tag "br"'):
        await bot.send_message(chat, "line<br>line")
    with pytest.raises(TelegramBadRequest, match="BUTTON_DATA_INVALID"):
        await bot.send_message(chat, "x", reply_markup=keyboard("x" * 65))
    with pytest.raises(TelegramBadRequest, match="message is too long"):
        await bot.send_message(chat, "x" * 4097)
    with pytest.raises(TelegramBadRequest, match="chat not found"):
        await bot.send_message(chat + 1, "x")
    assert len(emu.errors) == 4  # the page lists each one


async def test_photo_and_user_updates(emulated):
    emu, bot, chat = emulated
    image = next((CONTENT_DIR / "images").glob("*.png"))
    msg = await bot.send_photo(
        chat, FSInputFile(image), caption="<i>Q</i>", reply_markup=keyboard("pick")
    )
    assert msg.caption == "Q"
    assert msg.photo
    with pytest.raises(TelegramBadRequest, match="no text in the message"):
        await bot.edit_message_text("x", chat_id=chat, message_id=msg.message_id)

    emu.user_sends("/start", None)
    emu.user_clicks(msg.message_id, "pick")
    updates = await bot.get_updates(timeout=1)
    assert updates[0].message.text == "/start"
    query = updates[1].callback_query
    assert query.data == "pick"
    assert query.message.message_id == msg.message_id

    await bot.answer_callback_query(query.id, text="Saved")
    assert emu.notices[-1]["text"] == "Saved"
    with pytest.raises(TelegramBadRequest, match="query is too old"):
        await bot.answer_callback_query(query.id)


def test_init_data_passes_the_backend_check():
    emu = Emulator()
    parsed = safe_parse_webapp_init_data(DEFAULT_TOKEN, emu.init_data())
    assert parsed.user.id == emu.user["id"]
