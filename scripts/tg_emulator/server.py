"""Local Telegram emulator (dev-only tooling).

Fakes the Bot API methods this bot calls. The real bot runs against it
(`BOT_API_BASE` points aiogram here), and a chat page at the server root
looks like a Telegram private chat: messages, photos, inline buttons,
ForceReply, the command menu, and the Mini App in a side panel with
initData signed by the bot token. No Telegram account, phone number or
tunnel is needed.

It rejects what real Telegram rejects (unsupported HTML, too-long text or
captions, callback_data over 64 bytes, "message is not modified", non-HTTPS
Mini App URLs except localhost), so these bugs show up here first. The page
lists every error sent back to the bot.

State is in memory; a restart clears the chat but not the app's database.
Usage: scripts/dev-emulator.sh starts the whole stack.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import hmac
import html
import json
import re
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urlparse

from aiohttp import web

DEFAULT_TOKEN = "222222:EMULATOR-TOKEN-NOT-A-REAL-BOT"
DEFAULT_USER = {
    "id": 900_000_002,
    "is_bot": False,
    "first_name": "Dev",
    "username": "dev_user",
    "language_code": "en",
}
INDEX_HTML = Path(__file__).with_name("index.html")
# Telegram stops a button's spinner after roughly this long; a later
# answerCallbackQuery fails with "query is too old".
CALLBACK_TIMEOUT_S = 15
JSON_FIELDS = {"reply_markup", "commands", "scope", "menu_button", "allowed_updates"}


class BadRequest(Exception):
    pass


# Telegram's HTML subset: tag -> the tag the page renders (None: content only).
ALLOWED_TAGS = {
    **dict.fromkeys(["b", "strong"], "b"),
    **dict.fromkeys(["i", "em"], "i"),
    **dict.fromkeys(["u", "ins"], "u"),
    **dict.fromkeys(["s", "strike", "del"], "s"),
    **dict.fromkeys(["span", "tg-spoiler"], "span"),
    **{tag: tag for tag in ["code", "pre", "a", "blockquote"]},
    "tg-emoji": None,
}


class _TelegramHtml(HTMLParser):
    """Parses Telegram-flavoured HTML into plain text plus safe page HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.plain: list[str] = []
        self.out: list[str] = []
        self.stack: list[str] = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag not in ALLOWED_TAGS or (tag == "span" and attrs.get("class") != "tg-spoiler"):
            raise BadRequest(f'can\'t parse entities: Unsupported start tag "{tag}"')
        self.stack.append(tag)
        if tag == "a":
            href = attrs.get("href") or ""
            href = href if href.startswith(("http://", "https://", "tg://")) else "#"
            self.out.append(f'<a href="{html.escape(href)}" target="_blank" rel="noopener">')
        elif tag in ("span", "tg-spoiler"):
            self.out.append('<span class="spoiler">')
        elif tag == "blockquote":
            expandable = ' class="expandable"' if "expandable" in attrs else ""
            self.out.append(f"<blockquote{expandable}>")
        elif ALLOWED_TAGS[tag]:
            self.out.append(f"<{ALLOWED_TAGS[tag]}>")

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            raise BadRequest(f'can\'t parse entities: Unmatched end tag "{tag}"')
        self.stack.pop()
        if ALLOWED_TAGS[tag]:
            self.out.append(f"</{ALLOWED_TAGS[tag]}>")

    def handle_data(self, data):
        self.plain.append(data)
        self.out.append(html.escape(data))


def parse_text(text: str | None, parse_mode: str | None) -> tuple[str, str]:
    """(plain text as Telegram stores it, safe HTML for the page)."""
    text = text or ""
    if not parse_mode:
        return text, html.escape(text)
    if parse_mode.upper() != "HTML":
        raise BadRequest(f"parse_mode {parse_mode} is not emulated (only HTML)")
    parser = _TelegramHtml()
    parser.feed(text)
    parser.close()
    if parser.stack:
        tag = parser.stack[-1]
        raise BadRequest(
            f"can't parse entities: Can't find end tag corresponding to start tag \"{tag}\""
        )
    return "".join(parser.plain), "".join(parser.out)


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def check_web_app_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https" and parsed.hostname not in ("localhost", "127.0.0.1"):
        raise BadRequest(
            f"inline keyboard button Web App URL '{url}' is invalid: Only HTTPS links are allowed"
        )


def inline_markup(markup: dict | None) -> dict | None:
    """Validated inline keyboard, or None for no keyboard."""
    if not markup or "inline_keyboard" not in markup:
        return None
    for row in markup["inline_keyboard"]:
        for button in row:
            if not button.get("text"):
                raise BadRequest("inline keyboard button text is empty")
            if "callback_data" in button and not 1 <= len(button["callback_data"].encode()) <= 64:
                raise BadRequest("BUTTON_DATA_INVALID")
            if "web_app" in button:
                check_web_app_url(button["web_app"]["url"])
    return markup


class Emulator:
    def __init__(self, token: str = DEFAULT_TOKEN, user: dict | None = None) -> None:
        self.token = token
        self.user = dict(user or DEFAULT_USER)
        self.bot_user = {
            "id": int(token.split(":")[0]),
            "is_bot": True,
            "first_name": "Emulator bot",
            "username": "emulator_bot",
        }
        self.version = 0
        self.changed = asyncio.Event()
        self.updates: list[dict] = []
        self.next_update_id = 1
        self.next_id = 1  # message ids, file ids, query ids, notices, errors
        self.chats: dict[int, dict] = {}
        self.files: dict[str, tuple[bytes, str]] = {}
        self.commands: dict[str, list[dict]] = {}
        self.menu_button: dict | None = None
        self.queries: dict[str, dict] = {}
        self.notices: list[dict] = []
        self.errors: list[dict] = []
        self.chat(self.user["id"])

    # ---- bookkeeping ------------------------------------------------------

    def bump(self) -> None:
        self.version += 1
        self.changed.set()
        self.changed = asyncio.Event()

    def new_id(self) -> int:
        self.next_id += 1
        return self.next_id

    def error(self, method: str, description: str) -> None:
        self.errors.append({"id": self.new_id(), "method": method, "description": description})
        self.errors = self.errors[-20:]
        self.bump()

    def chat(self, chat_id: int) -> dict:
        """The chat, created on first use for the user and for groups."""
        if chat_id not in self.chats:
            if chat_id == self.user["id"]:
                api = {
                    "id": chat_id,
                    "type": "private",
                    "first_name": self.user["first_name"],
                    "username": self.user["username"],
                }
            elif chat_id < 0:
                kind = "supergroup" if str(chat_id).startswith("-100") else "group"
                api = {"id": chat_id, "type": kind, "title": f"Group {chat_id}"}
            else:
                raise BadRequest("chat not found")
            self.chats[chat_id] = {"api": api, "messages": []}
        return self.chats[chat_id]

    def find(self, chat_id: int, message_id: int) -> dict | None:
        messages = self.chats.get(chat_id, {"messages": []})["messages"]
        return next((m for m in messages if m["message_id"] == message_id), None)

    def push_update(self, update: dict) -> None:
        update["update_id"] = self.next_update_id
        self.next_update_id += 1
        self.updates.append(update)

    def add_message(self, chat_id: int, *, from_bot: bool, **fields) -> dict:
        msg = {
            "message_id": self.new_id(),
            "chat_id": chat_id,
            "from_bot": from_bot,
            "date": int(time.time()),
            "edited": False,
            **dict.fromkeys(["text", "html", "photo", "caption", "caption_html"]),
            "reply_markup": None,
            "force_reply": False,
            "reply_to": None,
            **fields,
        }
        self.chat(chat_id)["messages"].append(msg)
        self.bump()
        return msg

    def api_message(self, msg: dict, *, nested: bool = False) -> dict:
        out = {
            "message_id": msg["message_id"],
            "date": msg["date"],
            "chat": self.chats[msg["chat_id"]]["api"],
            "from": self.bot_user if msg["from_bot"] else self.user,
        }
        if msg["edited"]:
            out["edit_date"] = int(time.time())
        if msg["photo"]:
            fid = msg["photo"]
            out["photo"] = [{"file_id": fid, "file_unique_id": fid, "width": 0, "height": 0}]
            if msg["caption"]:
                out["caption"] = msg["caption"]
        else:
            out["text"] = msg["text"]
            if not msg["from_bot"] and msg["text"].startswith("/"):
                command = msg["text"].split()[0]
                out["entities"] = [{"type": "bot_command", "offset": 0, "length": len(command)}]
        if msg["reply_markup"]:
            out["reply_markup"] = msg["reply_markup"]
        if msg["reply_to"] and not nested:
            replied = self.find(msg["chat_id"], msg["reply_to"])
            if replied:
                out["reply_to_message"] = self.api_message(replied, nested=True)
        return out

    def bot_message(self, p: dict) -> dict:
        msg = self.find(int(p["chat_id"]), int(p["message_id"]))
        if msg is None:
            raise BadRequest("message to edit not found")
        if not msg["from_bot"]:
            raise BadRequest("message can't be edited")
        return msg

    def apply_edit(self, msg: dict, changes: dict) -> dict:
        if all(msg[key] == value for key, value in changes.items()):
            raise BadRequest(
                "message is not modified: specified new message content and reply markup are "
                "exactly the same as a current content and reply markup of the message"
            )
        msg.update(changes, edited=True)
        self.bump()
        return self.api_message(msg)

    def send_markup(self, markup: dict | None, method: str) -> dict:
        if markup and ("keyboard" in markup or "remove_keyboard" in markup):
            self.error(method, "reply keyboards are not emulated; the message shows without it")
        return {
            "reply_markup": inline_markup(markup),
            "force_reply": bool(markup and markup.get("force_reply")),
        }

    def init_data(self) -> str:
        """Mini App initData for the user, signed like Telegram signs it."""
        user = {k: self.user[k] for k in ("id", "first_name", "username", "language_code")}
        fields = {
            "auth_date": str(int(time.time())),
            "query_id": "AAEmulatorQuery",
            "user": json.dumps(user, separators=(",", ":")),
        }
        check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
        secret = hmac.new(b"WebAppData", self.token.encode(), hashlib.sha256).digest()
        fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        return urlencode(fields)

    # ---- Bot API methods --------------------------------------------------

    def get_me(self, p, files):
        return {
            **self.bot_user,
            "can_join_groups": False,
            "can_read_all_group_messages": False,
            "supports_inline_queries": False,
        }

    def get_webhook_info(self, p, files):
        return {
            "url": "",
            "has_custom_certificate": False,
            "pending_update_count": len(self.updates),
        }

    def delete_webhook(self, p, files):
        return True

    async def get_updates(self, p, files):
        offset, limit = int(p.get("offset", 0)), int(p.get("limit", 100))
        deadline = asyncio.get_running_loop().time() + int(p.get("timeout", 0))
        while True:
            if offset:
                self.updates = [u for u in self.updates if u["update_id"] >= offset]
            left = deadline - asyncio.get_running_loop().time()
            if self.updates or left <= 0:
                return self.updates[:limit]
            try:
                await asyncio.wait_for(self.changed.wait(), left)
            except TimeoutError:
                pass

    def send_message(self, p, files):
        chat_id = int(p["chat_id"])
        self.chat(chat_id)
        plain, safe = parse_text(p.get("text"), p.get("parse_mode"))
        if not plain.strip():
            raise BadRequest("message text is empty")
        if utf16_len(plain) > 4096:
            raise BadRequest("message is too long")
        markup = self.send_markup(p.get("reply_markup"), "sendMessage")
        msg = self.add_message(chat_id, from_bot=True, text=plain, html=safe, **markup)
        return self.api_message(msg)

    def send_photo(self, p, files):
        chat_id = int(p["chat_id"])
        self.chat(chat_id)
        photo = p["photo"]
        if photo.startswith("attach://"):
            data, filename = files[photo.removeprefix("attach://")]
            photo = f"emu-photo-{self.new_id()}"
            self.files[photo] = (data, filename)
        elif photo not in self.files:
            raise BadRequest("wrong file identifier/HTTP URL specified")
        caption, caption_html = parse_text(p.get("caption"), p.get("parse_mode"))
        if utf16_len(caption) > 1024:
            raise BadRequest("message caption is too long")
        markup = self.send_markup(p.get("reply_markup"), "sendPhoto")
        msg = self.add_message(
            chat_id,
            from_bot=True,
            photo=photo,
            caption=caption,
            caption_html=caption_html,
            **markup,
        )
        return self.api_message(msg)

    def edit_message_text(self, p, files):
        msg = self.bot_message(p)
        if msg["photo"]:
            raise BadRequest("there is no text in the message to edit")
        plain, safe = parse_text(p.get("text"), p.get("parse_mode"))
        if not plain.strip():
            raise BadRequest("message text is empty")
        if utf16_len(plain) > 4096:
            raise BadRequest("message is too long")
        # Like Telegram: an edit without reply_markup removes the keyboard.
        markup = inline_markup(p.get("reply_markup"))
        return self.apply_edit(msg, {"text": plain, "html": safe, "reply_markup": markup})

    def edit_message_caption(self, p, files):
        msg = self.bot_message(p)
        if not msg["photo"]:
            raise BadRequest("there is no caption in the message to edit")
        caption, caption_html = parse_text(p.get("caption"), p.get("parse_mode"))
        if utf16_len(caption) > 1024:
            raise BadRequest("message caption is too long")
        markup = inline_markup(p.get("reply_markup"))
        return self.apply_edit(
            msg, {"caption": caption, "caption_html": caption_html, "reply_markup": markup}
        )

    def edit_message_reply_markup(self, p, files):
        msg = self.bot_message(p)
        return self.apply_edit(msg, {"reply_markup": inline_markup(p.get("reply_markup"))})

    def delete_message(self, p, files):
        chat_id, message_id = int(p["chat_id"]), int(p["message_id"])
        msg = self.find(chat_id, message_id)
        if msg is None:
            raise BadRequest("message to delete not found")
        self.chats[chat_id]["messages"].remove(msg)
        self.bump()
        return True

    def answer_callback_query(self, p, files):
        query = self.queries.get(p["callback_query_id"])
        if query is None or query["answered"] or time.time() - query["at"] > CALLBACK_TIMEOUT_S:
            raise BadRequest("query is too old and response timeout expired or query ID is invalid")
        text = p.get("text") or ""
        if utf16_len(text) > 200:
            raise BadRequest("MESSAGE_TOO_LONG")
        query["answered"] = True
        if text:
            alert = str(p.get("show_alert", "")).lower() == "true"
            self.notices.append({"id": self.new_id(), "text": text, "alert": alert})
            self.notices = self.notices[-5:]
        self.bump()
        return True

    def set_my_commands(self, p, files):
        commands = p.get("commands") or []
        for command in commands:
            if not re.fullmatch(r"[a-z0-9_]{1,32}", command.get("command", "")):
                raise BadRequest("BOT_COMMAND_INVALID")
            if not 1 <= utf16_len(command.get("description", "")) <= 256:
                raise BadRequest("BOT_COMMAND_DESCRIPTION_INVALID")
        self.commands[p.get("language_code") or ""] = commands
        self.bump()
        return True

    def set_chat_menu_button(self, p, files):
        button = p.get("menu_button")
        if button and button.get("type") == "web_app":
            check_web_app_url(button["web_app"]["url"])
        self.menu_button = button
        self.bump()
        return True

    # ---- page actions -----------------------------------------------------

    def user_sends(self, text: str, reply_to: int | None) -> None:
        chat_id = self.user["id"]
        if reply_to is not None and self.find(chat_id, reply_to) is None:
            reply_to = None
        msg = self.add_message(
            chat_id, from_bot=False, text=text, html=html.escape(text), reply_to=reply_to
        )
        self.push_update({"message": self.api_message(msg)})

    def user_clicks(self, message_id: int, data: str) -> None:
        msg = self.find(self.user["id"], message_id)
        rows = ((msg or {}).get("reply_markup") or {}).get("inline_keyboard", [])
        buttons = [button for row in rows for button in row]
        if not any(b.get("callback_data") == data for b in buttons):
            raise BadRequest("the message no longer has this button")
        query_id = str(self.new_id())
        self.queries[query_id] = {"message_id": message_id, "answered": False, "at": time.time()}
        query = {
            "id": query_id,
            "from": self.user,
            "message": self.api_message(msg),
            "chat_instance": "emulator",
            "data": data,
        }
        self.push_update({"callback_query": query})
        self.bump()

    def page_state(self) -> dict:
        now = time.time()
        for query_id, query in self.queries.items():
            if not query["answered"] and now - query["at"] > CALLBACK_TIMEOUT_S:
                query["answered"] = True
                self.error("answerCallbackQuery", f"callback query {query_id} was never answered")
        lang = self.user["language_code"]
        return {
            "version": self.version,
            "user": self.user,
            "bot": self.bot_user,
            "chats": [
                {
                    "id": chat_id,
                    "title": chat["api"].get("title") or self.bot_user["first_name"],
                    "messages": [self.page_message(m) for m in chat["messages"]],
                }
                for chat_id, chat in self.chats.items()
            ],
            "commands": self.commands.get(lang, self.commands.get("", [])),
            "menu_button": self.menu_button,
            "pending": [q["message_id"] for q in self.queries.values() if not q["answered"]],
            "notices": self.notices,
            "errors": self.errors,
        }

    def page_message(self, msg: dict) -> dict:
        replied = msg["reply_to"] and self.find(msg["chat_id"], msg["reply_to"])
        reply_text = replied and (replied["text"] or replied["caption"] or "Photo")[:80]
        return {
            "id": msg["message_id"],
            "out": not msg["from_bot"],
            "html": msg["html"],
            "photo": f"/_emu/photo/{msg['photo']}" if msg["photo"] else None,
            "caption": msg["caption_html"],
            "keyboard": (msg["reply_markup"] or {}).get("inline_keyboard", []),
            "force_reply": msg["force_reply"],
            "reply_to": reply_text or None,
            "edited": msg["edited"],
        }


METHODS = {
    "getme": Emulator.get_me,
    "getwebhookinfo": Emulator.get_webhook_info,
    "deletewebhook": Emulator.delete_webhook,
    "getupdates": Emulator.get_updates,
    "sendmessage": Emulator.send_message,
    "sendphoto": Emulator.send_photo,
    "editmessagetext": Emulator.edit_message_text,
    "editmessagecaption": Emulator.edit_message_caption,
    "editmessagereplymarkup": Emulator.edit_message_reply_markup,
    "deletemessage": Emulator.delete_message,
    "answercallbackquery": Emulator.answer_callback_query,
    "setmycommands": Emulator.set_my_commands,
    "setchatmenubutton": Emulator.set_chat_menu_button,
}

EMULATOR = web.AppKey("emulator", Emulator)


async def _read_params(request: web.Request) -> tuple[dict, dict]:
    if request.content_type == "application/json":
        return await request.json(), {}
    params, files = {}, {}
    for key, value in (await request.post()).items():
        if isinstance(value, web.FileField):
            files[key] = (value.file.read(), value.filename)
        elif key in JSON_FIELDS:
            params[key] = json.loads(value)
        else:
            params[key] = value
    return params, files


async def bot_api(request: web.Request) -> web.Response:
    emu = request.app[EMULATOR]
    if request.match_info["token"] != emu.token:
        return web.json_response(
            {"ok": False, "error_code": 401, "description": "Unauthorized"}, status=401
        )
    method = request.match_info["method"]
    handler = METHODS.get(method.lower())
    if handler is None:
        emu.error(method, "method is not emulated")
        return web.json_response(
            {"ok": False, "error_code": 404, "description": "Not Found: method not found"},
            status=404,
        )
    params, files = await _read_params(request)
    try:
        result = handler(emu, params, files)
        if asyncio.iscoroutine(result):
            result = await result
    except BadRequest as exc:
        emu.error(method, str(exc))
        return web.json_response(
            {"ok": False, "error_code": 400, "description": f"Bad Request: {exc}"}, status=400
        )
    return web.json_response({"ok": True, "result": result})


async def page(request: web.Request) -> web.Response:
    return web.FileResponse(INDEX_HTML)


async def page_state(request: web.Request) -> web.Response:
    """Long poll: returns as soon as the state is newer than `since`."""
    emu = request.app[EMULATOR]
    since = int(request.query.get("since", -1))
    if emu.version <= since:
        try:
            await asyncio.wait_for(emu.changed.wait(), 25)
        except TimeoutError:
            pass
    return web.json_response(emu.page_state())


async def page_action(request: web.Request) -> web.Response:
    emu = request.app[EMULATOR]
    body = await request.json()
    action = request.match_info["action"]
    try:
        if action == "send":
            emu.user_sends(body["text"], body.get("reply_to"))
        elif action == "click":
            emu.user_clicks(int(body["message_id"]), body["data"])
        elif action == "lang":
            emu.user["language_code"] = body["language_code"]
            emu.bump()
        elif action == "clear":
            for chat in emu.chats.values():
                chat["messages"].clear()
            emu.errors.clear()
            emu.bump()
        else:
            raise web.HTTPNotFound()
    except BadRequest as exc:
        return web.json_response({"error": str(exc)}, status=400)
    return web.json_response({"ok": True})


async def init_data(request: web.Request) -> web.Response:
    return web.json_response({"init_data": request.app[EMULATOR].init_data()})


async def photo(request: web.Request) -> web.Response:
    data, filename = request.app[EMULATOR].files[request.match_info["file_id"]]
    content_type = "image/png" if filename.endswith(".png") else "image/jpeg"
    return web.Response(body=data, content_type=content_type)


def create_app(emulator: Emulator) -> web.Application:
    app = web.Application(client_max_size=20 * 1024 * 1024)
    app[EMULATOR] = emulator
    app.router.add_post("/bot{token}/{method}", bot_api)
    app.router.add_get("/bot{token}/{method}", bot_api)
    app.router.add_get("/", page)
    app.router.add_get("/_emu/state", page_state)
    app.router.add_get("/_emu/init-data", init_data)
    app.router.add_get("/_emu/photo/{file_id}", photo)
    app.router.add_post("/_emu/{action}", page_action)
    return app


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--token", default=DEFAULT_TOKEN)
    args = parser.parse_args()

    async def build() -> web.Application:
        return create_app(Emulator(args.token))

    web.run_app(build(), host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
