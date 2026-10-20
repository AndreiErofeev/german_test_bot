"""Shared fake aiogram Bot API transport + Update builders for handler tests.

A fake `BaseSession` records outgoing Bot API method calls in-memory, and
`Dispatcher.feed_update` drives the real routing (Router + filters) exactly
as production does — no network, no mocking of our own code. Mirrors the
pattern established in the original tests/test_bot_start.py.

The fake also models one real Bot API behavior that matters for handler
correctness: editing a message to content + markup identical to what it
already has fails with 400 "message is not modified". Without simulating
that, double-tap/duplicate-callback bugs are structurally untestable.
"""

from __future__ import annotations

from itertools import count

from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageCaption,
    EditMessageReplyMarkup,
    EditMessageText,
    GetFile,
    GetMe,
    GetWebhookInfo,
    SendDocument,
    SendMessage,
    SendPhoto,
    SetChatMenuButton,
    SetMyCommands,
    SetMyDescription,
    SetMyShortDescription,
    SetWebhook,
    TelegramMethod,
)
from aiogram.methods.base import TelegramType
from aiogram.types import (
    Chat,
    File,
    InlineKeyboardMarkup,
    Message,
    PhotoSize,
    Update,
    User,
    WebhookInfo,
)

# Fake bot identity for GetMe (needed to build the exam result card's share
# deep link, `https://t.me/<username>` — issue #9).
FAKE_BOT_USERNAME = "test_einbuergerungstest_bot"

# aiogram prefixes "Telegram server says - " itself when rendering the error.
NOT_MODIFIED = (
    "Bad Request: message is not modified: specified new message content and reply markup "
    "are exactly the same as a current content and reply markup of the message"
)


def _markup_key(markup: InlineKeyboardMarkup | None) -> object:
    return markup.model_dump() if markup is not None else None


class RecordingSession(BaseSession):
    """Fake Bot API transport: no network, just records what was sent."""

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[TelegramMethod] = []
        self._message_ids = count(100)
        # (chat_id, message_id) -> {"content": text-or-caption, "markup": ...}
        # so the edit methods can reject true no-ops the way Telegram does.
        self._messages: dict[tuple[int, int], dict] = {}
        # chat_ids that simulate having blocked the bot (issue #13 reminders):
        # sendMessage to one of these raises TelegramForbiddenError instead
        # of succeeding, mirroring the real Bot API.
        self.blocked_chat_ids: set[int] = set()
        # chat_id -> exception that sendMessage to that chat raises.
        self.send_errors: dict[int, Exception] = {}
        # chat_id -> exception that sendPhoto to that chat raises.
        self.photo_errors: dict[int, Exception] = {}
        # chat_id -> exception that sendDocument to that chat raises.
        self.document_errors: dict[int, Exception] = {}
        # id(SendMessage call) -> message id the fake gave it, so a test can
        # reply to a message the bot sent.
        self.sent_ids: dict[int, int] = {}
        # The webhook URL getWebhookInfo reports (issue #2); "" = none set.
        self.webhook_url = ""
        # Edits the fake rejected with "message is not modified", so a test
        # can assert the bot never makes a pointless edit.
        self.not_modified: list[TelegramMethod] = []
        # file_id -> bytes that getFile + the file download return, so a
        # handler can download a photo or document the user sent.
        self.files: dict[str, bytes] = {}
        # file_id -> exception that getFile raises (e.g. "file is too big").
        self.file_errors: dict[str, Exception] = {}
        self.closed = False

    async def close(self) -> None:
        self.closed = True

    def _apply_edit(
        self,
        method: TelegramMethod,
        chat_id: int,
        message_id: int,
        content: object,
        markup: InlineKeyboardMarkup | None,
        *,
        content_known: bool,
    ) -> bool:
        """Record an edit, raising like Telegram if nothing would change.

        `content_known=False` (editMessageReplyMarkup) keeps the previously
        recorded content and compares markup only.
        """
        key = (chat_id, message_id)
        known = self._messages.get(key)
        if known is not None:
            same_content = (not content_known) or known["content"] == content
            if same_content and known["markup"] == _markup_key(markup):
                self.not_modified.append(method)
                raise TelegramBadRequest(method=method, message=NOT_MODIFIED)
        new_content = content if content_known else (known or {}).get("content")
        self._messages[key] = {"content": new_content, "markup": _markup_key(markup)}
        return True

    async def make_request(
        self, bot: Bot, method: TelegramMethod[TelegramType], timeout: int | None = None
    ) -> TelegramType:
        self.calls.append(method)

        if isinstance(method, SendMessage):
            if method.chat_id in self.blocked_chat_ids:
                raise TelegramForbiddenError(
                    method=method, message="Forbidden: bot was blocked by the user"
                )
            if method.chat_id in self.send_errors:
                raise self.send_errors[method.chat_id]
            message_id = next(self._message_ids)
            self.sent_ids[id(method)] = message_id
            self._messages[(method.chat_id, message_id)] = {
                "content": method.text,
                "markup": _markup_key(method.reply_markup),
            }
            return Message.model_construct(
                message_id=message_id,
                date=0,
                chat=Chat(id=method.chat_id, type="private"),
                text=method.text,
            )
        if isinstance(method, SendPhoto) and method.chat_id in self.photo_errors:
            raise self.photo_errors[method.chat_id]
        if isinstance(method, SendDocument) and method.chat_id in self.document_errors:
            raise self.document_errors[method.chat_id]
        if isinstance(method, SendDocument):
            return Message.model_construct(
                message_id=next(self._message_ids),
                date=0,
                chat=Chat(id=method.chat_id, type="private"),
                caption=method.caption,
            )
        if isinstance(method, SendPhoto):
            message_id = next(self._message_ids)
            self._messages[(method.chat_id, message_id)] = {
                "content": method.caption,
                "markup": _markup_key(method.reply_markup),
            }
            return Message.model_construct(
                message_id=message_id,
                date=0,
                chat=Chat(id=method.chat_id, type="private"),
                photo=[PhotoSize(file_id="fake", file_unique_id="fake", width=1, height=1)],
                caption=method.caption,
            )
        if isinstance(method, EditMessageText):
            return self._apply_edit(
                method,
                method.chat_id,
                method.message_id,
                method.text,
                method.reply_markup,
                content_known=True,
            )
        if isinstance(method, EditMessageCaption):
            return self._apply_edit(
                method,
                method.chat_id,
                method.message_id,
                method.caption,
                method.reply_markup,
                content_known=True,
            )
        if isinstance(method, EditMessageReplyMarkup):
            return self._apply_edit(
                method,
                method.chat_id,
                method.message_id,
                None,
                method.reply_markup,
                content_known=False,
            )
        if isinstance(method, AnswerCallbackQuery):
            return True
        if isinstance(method, SetChatMenuButton):
            return True
        if isinstance(method, (SetMyCommands, SetMyDescription, SetMyShortDescription)):
            return True
        if isinstance(method, SetWebhook):
            return True
        if isinstance(method, GetWebhookInfo):
            return WebhookInfo(
                url=self.webhook_url, has_custom_certificate=False, pending_update_count=0
            )
        if isinstance(method, GetFile) and method.file_id in self.file_errors:
            raise self.file_errors[method.file_id]
        if isinstance(method, GetFile):
            data = self.files[method.file_id]
            return File(
                file_id=method.file_id,
                file_unique_id=method.file_id,
                file_size=len(data),
                file_path=f"files/{method.file_id}",
            )
        if isinstance(method, GetMe):
            return User(
                id=bot.id, is_bot=True, first_name="Test Bot", username=FAKE_BOT_USERNAME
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
        file_id = url.rsplit("/files/", 1)[1]
        yield self.files[file_id]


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


def message_update(
    *,
    update_id: int,
    chat_id: int,
    text: str,
    message_id: int = 10,
    first_name: str = "Test",
    username: str | None = None,
    reply_to_message: dict | None = None,
    language_code: str | None = None,
    chat_type: str = "private",
    from_id: int | None = None,
) -> Update:
    """A plain text message Update (e.g. a `/command arg` invocation), or a
    reply to a previous message when `reply_to_message` is given (issue #12:
    matching a `/feedback` ForceReply prompt — see `bot_message` below).
    `from_id` defaults to `chat_id` (a private chat); set it for a group.
    """
    sender_id = chat_id if from_id is None else from_id
    from_user: dict = {"id": sender_id, "is_bot": False, "first_name": first_name}
    if username is not None:
        from_user["username"] = username
    if language_code is not None:
        from_user["language_code"] = language_code
    message: dict = {
        "message_id": message_id,
        "date": 0,
        "chat": {"id": chat_id, "type": chat_type},
        "from": from_user,
        "text": text,
    }
    if reply_to_message is not None:
        message["reply_to_message"] = reply_to_message
    return Update.model_validate({"update_id": update_id, "message": message})


def bot_message(
    *,
    message_id: int,
    chat_id: int,
    text: str,
    from_id: int = 999999,
    chat_type: str = "private",
    is_bot: bool = True,
) -> dict:
    """A message "from" the bot itself, for use as `reply_to_message` in
    `message_update` (issue #12's stateless ForceReply matching). Pass the
    test Bot's own `bot.id` as `from_id` where a handler checks the sender
    is this bot; `is_bot=False` makes it a human's message.
    """
    return {
        "message_id": message_id,
        "date": 0,
        "chat": {"id": chat_id, "type": chat_type},
        "from": {"id": from_id, "is_bot": is_bot, "first_name": "Test Bot"},
        "text": text,
    }


def callback_update(
    *,
    update_id: int,
    chat_id: int,
    message_id: int,
    data: str,
    photo: bool = False,
    text: str | None = None,
    caption: str | None = None,
    reply_markup: dict | None = None,
    language_code: str | None = None,
) -> Update:
    """Build a CallbackQuery update as if the user tapped an inline button on
    a message we previously sent (photo=True mirrors a sendPhoto message).
    `reply_markup` mirrors the tapped message's current inline keyboard, for
    handlers that rebuild the keyboard from the callback's own snapshot
    (issue #22's review entry keeps the result card's other buttons).
    """
    message: dict = {
        "message_id": message_id,
        "date": 0,
        "chat": {"id": chat_id, "type": "private"},
    }
    if reply_markup is not None:
        message["reply_markup"] = reply_markup
    if photo:
        message["photo"] = [
            {"file_id": "fake", "file_unique_id": "fake", "width": 1, "height": 1}
        ]
        if caption is not None:
            message["caption"] = caption
    else:
        message["text"] = text if text is not None else ""

    from_user: dict = {"id": chat_id, "is_bot": False, "first_name": "Test"}
    if language_code is not None:
        from_user["language_code"] = language_code
    return Update.model_validate(
        {
            "update_id": update_id,
            "callback_query": {
                "id": str(update_id),
                "from": from_user,
                "message": message,
                "chat_instance": "test-chat-instance",
                "data": data,
            },
        }
    )


def media_update(
    *,
    update_id: int,
    chat_id: int,
    photo_file_id: str | None = None,
    document_file_id: str | None = None,
    file_size: int | None = None,
    mime_type: str = "image/png",
    caption: str | None = None,
) -> Update:
    """A private message with a photo (several sizes, the last is the
    largest, as Telegram sends them) or a document."""
    message: dict = {
        "message_id": 10,
        "date": 0,
        "chat": {"id": chat_id, "type": "private"},
        "from": {"id": chat_id, "is_bot": False, "first_name": "Test"},
    }
    if photo_file_id is not None:
        message["photo"] = [
            {"file_id": "thumb", "file_unique_id": "thumb", "width": 90, "height": 90},
            {
                "file_id": photo_file_id,
                "file_unique_id": photo_file_id,
                "width": 800,
                "height": 400,
                **({"file_size": file_size} if file_size is not None else {}),
            },
        ]
    if document_file_id is not None:
        message["document"] = {
            "file_id": document_file_id,
            "file_unique_id": document_file_id,
            "mime_type": mime_type,
            **({"file_size": file_size} if file_size is not None else {}),
        }
    if caption is not None:
        message["caption"] = caption
    return Update.model_validate({"update_id": update_id, "message": message})
