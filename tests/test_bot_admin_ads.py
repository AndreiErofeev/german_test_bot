"""Admin menu -> Ads: the owner sets, toggles and previews the three ad slots."""

from __future__ import annotations

import pytest
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import (
    AnswerCallbackQuery,
    EditMessageText,
    SendDocument,
    SendMessage,
    SendPhoto,
)
from sqlalchemy import func, select

from backend.bot.handlers.admin_ads import AdInput
from backend.bot.setup import build_dispatcher
from backend.core import ads
from backend.core.i18n import t
from backend.core.models import AdSlot, Feedback, User
from tests.telegram_fakes import (
    bot_message,
    callback_update,
    make_bot,
    media_update,
    message_update,
)
from tests.test_ads_api import _dashboard, fake_bot_token  # noqa: F401
from tests.test_bot_admin import ADMIN_ID, OTHER_ID, admin_id  # noqa: F401
from tests.test_exam import _finish_exam_and_get_card

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
GIF = b"GIF89a" + b"\x00" * 32


def _buttons(markup) -> list[tuple[str, str]]:
    return [(b.text, b.callback_data) for row in markup.inline_keyboard for b in row]


class Chat:
    """One dispatcher and bot for a whole conversation, so FSM state carries over."""

    def __init__(self, db_sessionmaker, chat_id: int = ADMIN_ID) -> None:
        self.dp = build_dispatcher(sessionmaker=db_sessionmaker)
        self.bot = make_bot()
        self.chat_id = chat_id
        self._ids = iter(range(1000, 2000))

    async def tap(self, data: str) -> list:
        return await self._feed(
            callback_update(
                update_id=next(self._ids), chat_id=self.chat_id, message_id=50, data=data
            )
        )

    async def send(self, text: str, reply_to_text: str | None = None, reply_to=None) -> list:
        """`reply_to` is a SendMessage the bot sent: a Telegram Reply to it."""
        reply = None
        if reply_to_text is not None:
            reply = bot_message(
                message_id=11, chat_id=self.chat_id, text=reply_to_text, from_id=self.bot.id
            )
        if reply_to is not None:
            reply = bot_message(
                message_id=12, chat_id=self.chat_id, text=reply_to.text, from_id=self.bot.id
            )
            if reply_to.reply_markup is not None:
                reply["reply_markup"] = reply_to.reply_markup.model_dump(exclude_none=True)
        return await self._feed(
            message_update(
                update_id=next(self._ids),
                chat_id=self.chat_id,
                text=text,
                reply_to_message=reply,
            )
        )

    async def send_media(self, data: bytes, **kwargs) -> list:
        file_id = f"file{len(self.bot.session.files)}"
        self.bot.session.files[file_id] = data
        if "document" in kwargs:
            kwargs.pop("document")
            kwargs["document_file_id"] = file_id
        else:
            kwargs["photo_file_id"] = file_id
        return await self._feed(
            media_update(update_id=next(self._ids), chat_id=self.chat_id, **kwargs)
        )

    async def _feed(self, update) -> list:
        start = len(self.bot.session.calls)
        await self.dp.feed_update(self.bot, update)
        return self.bot.session.calls[start:]

    async def close(self) -> None:
        await self.bot.session.close()


@pytest.fixture
async def chat(db_sessionmaker, admin_id):  # noqa: F811
    c = Chat(db_sessionmaker)
    yield c
    await c.close()


def _texts(calls) -> list[str]:
    return [c.text for c in calls if isinstance(c, (SendMessage, EditMessageText))]


def _alerts(calls) -> list[str]:
    return [c.text for c in calls if isinstance(c, AnswerCallbackQuery) and c.text]


async def _slot(db_session, slot: str) -> AdSlot | None:
    db_session.expire_all()
    return await ads.load_slot(db_session, slot)


async def test_admin_menu_has_an_ads_button(chat):
    calls = await chat.send("/admin")

    assert ("Ads", "admin:ads") in _buttons(calls[0].reply_markup)


async def test_overview_shows_one_toggle_per_slot_with_its_state(chat, db_session):
    await ads.set_text(db_session, "home_banner", "Home ad")
    await ads.set_enabled(db_session, "home_banner", True)
    await ads.set_text(db_session, "exam_result", "Exam ad")
    await ads.set_enabled(db_session, "exam_result", True)

    calls = await chat.tap("admin:ads")

    edit = next(c for c in calls if isinstance(c, EditMessageText))
    buttons = _buttons(edit.reply_markup)
    assert ("✅ Home banner", "admin:ads:toggle:home_banner") in buttons
    assert ("⬜ Practice banner", "admin:ads:toggle:practice_banner") in buttons
    assert ("✅ Exam result line", "admin:ads:toggle:exam_result") in buttons
    for slot in ads.SLOTS:
        assert any(data == f"admin:ads:slot:{slot}" for _, data in buttons)


async def test_one_tap_toggles_that_slot_alone(chat, db_session):
    for slot in ads.SLOTS:
        await ads.set_text(db_session, slot, f"Ad {slot}")

    calls = await chat.tap("admin:ads:toggle:practice_banner")

    edit = next(c for c in calls if isinstance(c, EditMessageText))
    assert ("✅ Practice banner", "admin:ads:toggle:practice_banner") in _buttons(edit.reply_markup)
    db_session.expire_all()
    assert set(await ads.load_enabled_ads(db_session)) == {"practice_banner"}

    await chat.tap("admin:ads:toggle:exam_result")
    await chat.tap("admin:ads:toggle:practice_banner")

    db_session.expire_all()
    assert set(await ads.load_enabled_ads(db_session)) == {"exam_result"}


async def test_enabling_an_empty_slot_is_refused_with_a_reason(chat, db_session):
    calls = await chat.tap("admin:ads:toggle:home_banner")

    assert _alerts(calls) == ["This slot has no text or image yet, so it cannot be enabled."]
    assert not any(isinstance(c, EditMessageText) for c in calls)
    db_session.expire_all()
    assert await ads.load_enabled_ads(db_session) == {}


async def test_slot_screen_shows_current_content_escaped(chat, db_session):
    await ads.set_text(db_session, "home_banner", "Kurs <b> & mehr")
    await ads.set_link(db_session, "home_banner", "https://example.com/?a=1&b=2")
    await ads.set_image(db_session, "home_banner", PNG)

    calls = await chat.tap("admin:ads:slot:home_banner")

    edit = next(c for c in calls if isinstance(c, EditMessageText))
    assert "Home banner" in edit.text
    assert "Off" in edit.text
    assert "Kurs &lt;b&gt; &amp; mehr" in edit.text
    assert "https://example.com/?a=1&amp;b=2" in edit.text
    assert "image/png" in edit.text
    buttons = [data for _, data in _buttons(edit.reply_markup)]
    for action in ("onoff", "text", "link", "image", "noimage", "preview", "clear"):
        assert f"admin:ads:{action}:home_banner" in buttons
    assert "admin:ads" in buttons


async def test_bot_slot_screen_has_no_image_buttons(chat):
    calls = await chat.tap("admin:ads:slot:exam_result")

    edit = next(c for c in calls if isinstance(c, EditMessageText))
    buttons = [data for _, data in _buttons(edit.reply_markup)]
    assert "admin:ads:image:exam_result" not in buttons
    assert "admin:ads:noimage:exam_result" not in buttons


async def test_set_text_then_enable_shows_the_ad_on_the_next_dashboard(
    chat,
    app,
    client,
    db_session,
    db_sessionmaker,
    fake_bot_token,  # noqa: F811
):
    prompt = await chat.tap("admin:ads:text:home_banner")
    assert "120" in _texts(prompt)[0]
    assert ("Cancel", "admin:ads:cancel") in _buttons(
        next(c for c in prompt if isinstance(c, SendMessage)).reply_markup
    )

    stored = await chat.send("Learn German fast")
    assert any("Learn German fast" in text for text in _texts(stored))

    before = await _dashboard(app, client, db_sessionmaker)
    await chat.tap("admin:ads:onoff:home_banner")
    after = await _dashboard(app, client, db_sessionmaker)

    assert "ads" not in before
    assert after["ads"] == {
        "home_banner": {"text": "Learn German fast", "link_url": None, "image_url": None}
    }


async def test_enabling_the_exam_slot_shows_the_line_on_the_next_result_card(
    chat, db_session, db_sessionmaker
):
    await chat.tap("admin:ads:text:exam_result")
    await chat.send("Sprachkurs")
    await chat.tap("admin:ads:link:exam_result")
    await chat.send("https://example.com/kurs")
    await chat.tap("admin:ads:toggle:exam_result")

    text = await _finish_exam_and_get_card(db_session, db_sessionmaker)

    assert text.endswith('🔸 Anzeige: <a href="https://example.com/kurs">Sprachkurs</a>')


async def test_text_over_the_limit_is_refused_and_the_admin_can_retry(chat, db_session):
    await chat.tap("admin:ads:text:exam_result")

    refused = await chat.send("x" * 201)
    assert any("the limit is 200" in text for text in _texts(refused))
    assert await _slot(db_session, "exam_result") is None

    await chat.send("x" * 200)
    assert (await _slot(db_session, "exam_result")).text == "x" * 200


async def test_non_https_link_is_refused_and_dash_removes_the_link(chat, db_session):
    await chat.tap("admin:ads:link:home_banner")
    refused = await chat.send("http://example.com")
    assert any("https://" in text for text in _texts(refused))

    await chat.send("https://example.com")
    assert (await _slot(db_session, "home_banner")).link_url == "https://example.com"

    await chat.tap("admin:ads:link:home_banner")
    await chat.send("-")
    assert (await _slot(db_session, "home_banner")).link_url is None


async def test_photo_is_downloaded_and_stored(chat, db_session):
    await chat.tap("admin:ads:image:home_banner")

    calls = await chat.send_media(PNG)

    ad = await _slot(db_session, "home_banner")
    assert (ad.image, ad.image_content_type) == (PNG, "image/png")
    assert any("image/png" in text for text in _texts(calls))


async def test_image_file_with_a_wrong_type_is_refused(chat, db_session):
    await chat.tap("admin:ads:image:home_banner")

    calls = await chat.send_media(GIF, document=True, mime_type="image/png")

    assert any("JPEG, PNG or WebP" in text for text in _texts(calls))
    assert await _slot(db_session, "home_banner") is None


async def test_too_big_image_is_refused_before_download(chat, db_session):
    await chat.tap("admin:ads:image:practice_banner")

    calls = await chat.send_media(PNG, file_size=ads.MAX_IMAGE_BYTES + 1)

    assert any("the limit is 1024 KB" in text for text in _texts(calls))
    assert await _slot(db_session, "practice_banner") is None


async def test_too_big_downloaded_image_is_refused(chat, db_session):
    await chat.tap("admin:ads:image:practice_banner")

    calls = await chat.send_media(PNG + b"\x00" * ads.MAX_IMAGE_BYTES, document=True)

    assert any("the limit is 1024 KB" in text for text in _texts(calls))
    assert await _slot(db_session, "practice_banner") is None


async def test_image_telegram_will_not_hand_over_is_refused_as_too_big(chat, db_session):
    await chat.tap("admin:ads:image:home_banner")
    chat.bot.session.file_errors["file0"] = TelegramBadRequest(
        method=None, message="Bad Request: file is too big"
    )

    calls = await chat.send_media(PNG, document=True)

    assert any("the limit is 1024 KB" in text for text in _texts(calls))
    assert await _slot(db_session, "home_banner") is None


async def test_text_in_the_image_step_is_refused(chat, db_session):
    await chat.tap("admin:ads:image:home_banner")

    calls = await chat.send("not an image")

    assert any("Send the image" in text for text in _texts(calls))
    assert await _slot(db_session, "home_banner") is None


async def test_bot_slot_refuses_an_image(chat, db_session):
    calls = await chat.tap("admin:ads:image:exam_result")

    assert _alerts(calls) == ["Only the Mini App slots can have an image."]
    await chat.send_media(PNG)
    assert await _slot(db_session, "exam_result") is None


@pytest.mark.parametrize("cancel", ["button", "command"])
async def test_cancel_leaves_the_input_step(chat, db_session, cancel):
    await chat.tap("admin:ads:text:home_banner")

    if cancel == "button":
        calls = await chat.tap("admin:ads:cancel")
    else:
        calls = await chat.send("/cancel")
    assert any("Cancelled" in text for text in _texts(calls))

    after = await chat.send("Should not be stored")
    assert after == []
    assert await _slot(db_session, "home_banner") is None


async def test_feedback_reply_during_a_pending_text_step_is_feedback_not_ad_text(chat, db_session):
    db_session.add(User(tg_user_id=ADMIN_ID, ui_lang="en", translation_lang="none"))
    await db_session.commit()
    await chat.tap("admin:ads:text:home_banner")

    await chat.send("/feedback")
    await chat.send("The app is great", reply_to_text=t("en", "feedback_prompt"))

    feedback = (await db_session.scalars(select(Feedback))).all()
    assert [f.text for f in feedback] == ["The app is great"]
    assert await _slot(db_session, "home_banner") is None


@pytest.mark.parametrize("command", ["/admin", "/help"])
async def test_a_command_during_input_is_handled_and_ends_the_step(chat, db_session, command):
    await chat.tap("admin:ads:text:home_banner")

    handled = await chat.send(command)
    assert any(isinstance(c, SendMessage) for c in handled)

    assert await chat.send("Later text") == []
    assert await _slot(db_session, "home_banner") is None


@pytest.mark.parametrize("text", ["/", "/   "])
async def test_a_bare_slash_during_input_ends_the_step_without_an_error(chat, db_session, text):
    await chat.tap("admin:ads:text:home_banner")

    await chat.send(text)

    assert await chat.send("Later text") == []
    assert await _slot(db_session, "home_banner") is None


@pytest.mark.parametrize("screen", ["admin:ads", "admin:ads:slot:practice_banner"])
async def test_opening_a_screen_ends_a_pending_input_step(chat, db_session, screen):
    await chat.tap("admin:ads:text:home_banner")

    await chat.tap(screen)

    assert await chat.send("Later text") == []
    assert await _slot(db_session, "home_banner") is None


async def test_a_reply_to_the_prompt_is_taken_as_input(chat, db_session):
    prompt = await chat.tap("admin:ads:text:home_banner")

    await chat.send("Replied text", reply_to=next(c for c in prompt if isinstance(c, SendMessage)))

    assert (await _slot(db_session, "home_banner")).text == "Replied text"


async def test_a_reply_to_the_prompt_without_its_keyboard_is_taken_as_input(chat, db_session):
    prompt = await chat.tap("admin:ads:text:home_banner")
    prompt_text = next(c for c in prompt if isinstance(c, SendMessage)).text

    await chat.send("Replied text", reply_to_text=prompt_text)

    assert (await _slot(db_session, "home_banner")).text == "Replied text"


async def test_a_reply_to_the_refusal_is_taken_as_input(chat, db_session):
    await chat.tap("admin:ads:link:home_banner")
    refused = await chat.send("http://example.com")
    refusal = next(c for c in refused if isinstance(c, SendMessage))

    await chat.send("https://example.com", reply_to=refusal)

    assert (await _slot(db_session, "home_banner")).link_url == "https://example.com"


async def test_remove_image_and_clear(chat, db_session):
    await ads.set_text(db_session, "home_banner", "Ad")
    await ads.set_image(db_session, "home_banner", PNG)
    await ads.set_enabled(db_session, "home_banner", True)

    await chat.tap("admin:ads:noimage:home_banner")
    ad = await _slot(db_session, "home_banner")
    assert (ad.image, ad.text, ad.enabled) == (None, "Ad", True)

    await chat.tap("admin:ads:clear:home_banner")
    ad = await _slot(db_session, "home_banner")
    assert (ad.text, ad.link_url, ad.image, ad.enabled) == (None, None, None, False)


async def test_removing_the_only_content_of_an_enabled_slot_is_refused(chat, db_session):
    await ads.set_image(db_session, "home_banner", PNG)
    await ads.set_enabled(db_session, "home_banner", True)

    calls = await chat.tap("admin:ads:noimage:home_banner")

    assert any("Disable it first" in text for text in _alerts(calls))
    assert (await _slot(db_session, "home_banner")).image == PNG


async def test_preview_of_the_bot_slot_sends_the_result_line_to_the_admin(chat, db_session):
    await ads.set_text(db_session, "exam_result", "Sprachkurs")
    await ads.set_link(db_session, "exam_result", "https://example.com/kurs")

    calls = await chat.tap("admin:ads:preview:exam_result")

    sent = [c for c in calls if isinstance(c, SendMessage)]
    assert [c.chat_id for c in sent] == [ADMIN_ID]
    assert '🔸 Anzeige: <a href="https://example.com/kurs">Sprachkurs</a>' in sent[0].text
    assert sent[0].link_preview_options.is_disabled is True


@pytest.mark.parametrize(("ui_lang", "label"), [("en", "🔸 Ad:"), ("ru", "🔸 Реклама:")])
async def test_preview_of_the_bot_slot_uses_the_admins_ui_language(
    chat, db_session, ui_lang, label
):
    db_session.add(User(tg_user_id=ADMIN_ID, ui_lang=ui_lang, translation_lang="none"))
    await db_session.commit()
    await ads.set_text(db_session, "exam_result", "Sprachkurs")

    calls = await chat.tap("admin:ads:preview:exam_result")

    sent = [c for c in calls if isinstance(c, SendMessage)]
    assert f"{label} Sprachkurs" in sent[0].text
    assert "Anzeige" not in sent[0].text


async def test_preview_of_a_banner_sends_image_text_and_link_to_the_admin(chat, db_session):
    await ads.set_text(db_session, "home_banner", "Kurs <b>")
    await ads.set_link(db_session, "home_banner", "https://example.com")
    await ads.set_image(db_session, "home_banner", PNG)

    calls = await chat.tap("admin:ads:preview:home_banner")

    photos = [c for c in calls if isinstance(c, SendPhoto)]
    assert [c.chat_id for c in photos] == [ADMIN_ID]
    assert "Kurs &lt;b&gt;" in photos[0].caption
    assert "https://example.com" in photos[0].caption


@pytest.mark.parametrize(
    ("data", "filename"), [(PNG, "home_banner.png"), (JPEG, "home_banner.jpg")], ids=["png", "jpg"]
)
async def test_preview_photo_file_name_has_the_extension_of_its_type(
    chat, db_session, data, filename
):
    await ads.set_image(db_session, "home_banner", data)

    calls = await chat.tap("admin:ads:preview:home_banner")

    assert [c.photo.filename for c in calls if isinstance(c, SendPhoto)] == [filename]


async def test_preview_falls_back_to_a_file_when_telegram_rejects_the_photo(
    chat, db_session, caplog
):
    await ads.set_text(db_session, "home_banner", "Wide banner")
    await ads.set_image(db_session, "home_banner", PNG)
    chat.bot.session.photo_errors[ADMIN_ID] = TelegramBadRequest(
        method=None, message="Bad Request: PHOTO_INVALID_DIMENSIONS"
    )

    calls = await chat.tap("admin:ads:preview:home_banner")

    documents = [c for c in calls if isinstance(c, SendDocument)]
    assert [c.chat_id for c in documents] == [ADMIN_ID]
    assert documents[0].document.filename == "home_banner.png"
    assert "Wide banner" in documents[0].caption
    assert "PHOTO_INVALID_DIMENSIONS" in caplog.text
    assert any(isinstance(c, AnswerCallbackQuery) for c in calls)


async def test_preview_says_so_when_telegram_rejects_photo_and_file(chat, db_session):
    await ads.set_image(db_session, "home_banner", PNG)
    error = TelegramBadRequest(method=None, message="Bad Request: IMAGE_PROCESS_FAILED")
    chat.bot.session.photo_errors[ADMIN_ID] = error
    chat.bot.session.document_errors[ADMIN_ID] = error

    calls = await chat.tap("admin:ads:preview:home_banner")

    assert _alerts(calls) == [
        "Telegram cannot show this image here, but the Mini App still shows it."
    ]


async def test_preview_of_an_empty_slot_says_so(chat):
    calls = await chat.tap("admin:ads:preview:practice_banner")

    assert _alerts(calls) == ["Nothing to preview: the slot is empty."]
    assert not any(isinstance(c, (SendMessage, SendPhoto)) for c in calls)


# --- non-admin ------------------------------------------------------------------

ALL_AD_CALLBACKS = ["admin:ads", "admin:ads:cancel"] + [
    f"admin:ads:{action}:{slot}"
    for action in (
        "toggle",
        "slot",
        "onoff",
        "text",
        "link",
        "image",
        "noimage",
        "clear",
        "preview",
    )
    for slot in ads.SLOTS
]


async def _seed_non_admin_with_content(db_session):
    db_session.add(
        User(tg_user_id=OTHER_ID, ui_lang="en", translation_lang="none", bundesland="BE")
    )
    await db_session.commit()
    for slot in ads.SLOTS:
        await ads.set_text(db_session, slot, "Ad")
    await ads.set_image(db_session, "home_banner", PNG)


async def _ad_state(db_session) -> list[tuple]:
    db_session.expire_all()
    rows = await db_session.scalars(select(AdSlot).order_by(AdSlot.slot))
    return [(r.slot, r.text, r.link_url, r.image, r.enabled) for r in rows]


@pytest.mark.usefixtures("admin_id")
async def test_non_admin_cannot_call_any_ad_action(db_session, db_sessionmaker):
    await _seed_non_admin_with_content(db_session)
    before = await _ad_state(db_session)
    other = Chat(db_sessionmaker, chat_id=OTHER_ID)

    for data in ALL_AD_CALLBACKS:
        assert await other.tap(data) == [], data
    assert await other.send("Some text") == []
    assert await other.send("/cancel") == []

    assert await _ad_state(db_session) == before
    assert await db_session.scalar(select(func.count()).select_from(User)) == 1
    await other.close()


@pytest.mark.parametrize("step", [AdInput.text, AdInput.link, AdInput.image])
@pytest.mark.usefixtures("admin_id")
async def test_non_admin_in_an_input_step_changes_nothing(db_session, db_sessionmaker, step):
    await _seed_non_admin_with_content(db_session)
    before = await _ad_state(db_session)
    other = Chat(db_sessionmaker, chat_id=OTHER_ID)
    state = other.dp.fsm.get_context(other.bot, chat_id=OTHER_ID, user_id=OTHER_ID)
    await state.set_state(step)
    await state.update_data(slot="home_banner")

    assert await other.send("https://example.com/forged") == []
    assert await other.send_media(PNG) == []

    assert await _ad_state(db_session) == before
    await other.close()
