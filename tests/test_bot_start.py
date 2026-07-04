"""Handler test with no network: a fake aiogram session records outgoing
Bot API method calls in-memory, and `Dispatcher.feed_update` drives the real
routing (Router + CommandStart filter) exactly as production does.
"""

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.methods import SendMessage, TelegramMethod
from aiogram.methods.base import TelegramType
from aiogram.types import Chat, Message, Update

from backend.bot.handlers import GREETING
from backend.bot.setup import build_dispatcher


class RecordingSession(BaseSession):
    """Fake Bot API transport: no network, just records what was sent."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod] = []

    async def close(self) -> None:
        pass

    async def make_request(
        self, bot: Bot, method: TelegramMethod[TelegramType], timeout: int | None = None
    ) -> TelegramType:
        self.calls.append(method)
        if isinstance(method, SendMessage):
            return Message.model_construct(
                message_id=1,
                date=0,
                chat=Chat(id=method.chat_id, type="private"),
                text=method.text,
            )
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


def _start_update(chat_id: int = 42) -> Update:
    return Update.model_validate(
        {
            "update_id": 1,
            "message": {
                "message_id": 10,
                "date": 0,
                "chat": {"id": chat_id, "type": "private"},
                "from": {"id": chat_id, "is_bot": False, "first_name": "Test"},
                "text": "/start",
            },
        }
    )


async def test_start_command_replies_with_static_greeting():
    session = RecordingSession()
    bot = Bot(token="123456:TEST-TOKEN", session=session)
    dp = build_dispatcher()

    await dp.feed_update(bot, _start_update(chat_id=42))

    sent = [call for call in session.calls if isinstance(call, SendMessage)]
    assert len(sent) == 1
    assert sent[0].text == GREETING
    assert sent[0].chat_id == 42

    await bot.session.close()
