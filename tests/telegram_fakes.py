"""Shared fake aiogram Bot API transport + Update builders for handler tests.

A fake `BaseSession` records outgoing Bot API method calls in-memory, and
`Dispatcher.feed_update` drives the real routing (Router + filters) exactly
as production does — no network, no mocking of our own code. Mirrors the
pattern established in the original tests/test_bot_start.py.
"""

from __future__ import annotations

from itertools import count

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageCaption,
    EditMessageReplyMarkup,
    EditMessageText,
    SendMessage,
    SendPhoto,
    TelegramMethod,
)
from aiogram.methods.base import TelegramType
from aiogram.types import Chat, Message, PhotoSize, Update


class RecordingSession(BaseSession):
    """Fake Bot API transport: no network, just records what was sent."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod] = []
        self._message_ids = count(100)

    async def close(self) -> None:
        pass

    async def make_request(
        self, bot: Bot, method: TelegramMethod[TelegramType], timeout: int | None = None
    ) -> TelegramType:
        self.calls.append(method)

        if isinstance(method, SendMessage):
            return Message.model_construct(
                message_id=next(self._message_ids),
                date=0,
                chat=Chat(id=method.chat_id, type="private"),
                text=method.text,
            )
        if isinstance(method, SendPhoto):
            return Message.model_construct(
                message_id=next(self._message_ids),
                date=0,
                chat=Chat(id=method.chat_id, type="private"),
                photo=[PhotoSize(file_id="fake", file_unique_id="fake", width=1, height=1)],
                caption=method.caption,
            )
        if isinstance(method, (EditMessageText, EditMessageCaption, EditMessageReplyMarkup)):
            return True
        if isinstance(method, AnswerCallbackQuery):
            return True
        raise NotImplementedError(f"unhandled method in test: {method!r}")

    async def stream_content(
        self,
        url: str,
        headers: dict | None = None,
        timeout: int = 30,
        chunk_size: int = 65536,
        raise_for_status: bool = True,
    ):
        raise NotImplementedError


def make_bot() -> Bot:
    return Bot(token="123456:TEST-TOKEN", session=RecordingSession())


def start_update(update_id: int = 1, chat_id: int = 42) -> Update:
    return Update.model_validate(
        {
            "update_id": update_id,
            "message": {
                "message_id": 10,
                "date": 0,
                "chat": {"id": chat_id, "type": "private"},
                "from": {"id": chat_id, "is_bot": False, "first_name": "Test"},
                "text": "/start",
            },
        }
    )


def callback_update(
    *,
    update_id: int,
    chat_id: int,
    message_id: int,
    data: str,
    photo: bool = False,
    text: str | None = None,
    caption: str | None = None,
) -> Update:
    """Build a CallbackQuery update as if the user tapped an inline button on
    a message we previously sent (photo=True mirrors a sendPhoto message).
    """
    message: dict = {
        "message_id": message_id,
        "date": 0,
        "chat": {"id": chat_id, "type": "private"},
    }
    if photo:
        message["photo"] = [
            {"file_id": "fake", "file_unique_id": "fake", "width": 1, "height": 1}
        ]
        if caption is not None:
            message["caption"] = caption
    else:
        message["text"] = text if text is not None else ""

    return Update.model_validate(
        {
            "update_id": update_id,
            "callback_query": {
                "id": str(update_id),
                "from": {"id": chat_id, "is_bot": False, "first_name": "Test"},
                "message": message,
                "chat_instance": "test-chat-instance",
                "data": data,
            },
        }
    )
