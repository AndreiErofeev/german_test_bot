"""Admin menu -> Ads: the owner sets, toggles and previews the ad slots.

Only ADMIN_USER_ID can use it: every callback and every input step checks
the user id and silently does nothing for anyone else. Text, link and image
input uses an FSM step that /cancel or the Cancel button leaves. Messages
go out under HTML parse mode, so the admin's text is escaped.
"""

from __future__ import annotations

import html
import logging

from aiogram import Bot, F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LinkPreviewOptions,
    Message,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.bot.handlers.admin import ADS_CALLBACK, is_admin
from backend.core import ads
from backend.core.exam import render_ad_line
from backend.core.models import AdSlot, User

logger = logging.getLogger(__name__)

CANCEL_CALLBACK = f"{ADS_CALLBACK}:cancel"

SLOT_LABELS = {
    ads.HOME_BANNER: "Home banner",
    ads.PRACTICE_BANNER: "Practice banner",
    ads.EXAM_RESULT: "Exam result line",
}
SLOT_PLACES = {
    ads.HOME_BANNER: "Mini App, Home screen",
    ads.PRACTICE_BANNER: "Mini App, Practice screen",
    ads.EXAM_RESULT: "bot, under the exam result card",
}


class AdInput(StatesGroup):
    text = State()
    link = State()
    image = State()


def _cb(action: str, slot: str) -> str:
    return f"{ADS_CALLBACK}:{action}:{slot}"


def _markup(rows: list[list[tuple[str, str]]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=text, callback_data=data) for text, data in row]
            for row in rows
        ]
    )


CANCEL_KEYBOARD = _markup([[("Cancel", CANCEL_CALLBACK)]])


async def _overview(session: AsyncSession) -> tuple[str, InlineKeyboardMarkup]:
    enabled = await ads.load_enabled_ads(session)
    rows = [
        [
            (f"{'✅' if slot in enabled else '⬜'} {SLOT_LABELS[slot]}", _cb("toggle", slot)),
            ("Edit", _cb("slot", slot)),
        ]
        for slot in ads.SLOTS
    ]
    return "Ads\nTap a slot to switch it on or off. Edit opens its settings.", _markup(rows)


def _slot_screen(slot: str, ad: AdSlot | None) -> tuple[str, InlineKeyboardMarkup]:
    def shown(value: str | None) -> str:
        return html.escape(value) if value else "none"

    enabled = ad is not None and ad.enabled
    lines = [
        f"{SLOT_LABELS[slot]} ({SLOT_PLACES[slot]})",
        f"State: {'On' if enabled else 'Off'}",
        f"Text: {shown(ad and ad.text)}",
        f"Link: {shown(ad and ad.link_url)}",
    ]
    rows = [
        [("Disable" if enabled else "Enable", _cb("onoff", slot))],
        [("Set text", _cb("text", slot)), ("Set link", _cb("link", slot))],
    ]
    if slot in ads.MINIAPP_SLOTS:
        has_image = ad is not None and ad.image is not None
        image = f"{ad.image_content_type}, {len(ad.image) // 1024} KB" if has_image else "none"
        lines.append(f"Image: {image}")
        image_row = [("Set image", _cb("image", slot))]
        if has_image:
            image_row.append(("Remove image", _cb("noimage", slot)))
        rows.append(image_row)
    lines.append(f"Text limit: {ads.TEXT_LIMITS[slot]} characters.")
    rows += [
        [("Preview", _cb("preview", slot)), ("Clear", _cb("clear", slot))],
        [("« Back", ADS_CALLBACK)],
    ]
    return "\n".join(lines), _markup(rows)


async def _show(callback: CallbackQuery, text: str, markup: InlineKeyboardMarkup | None) -> None:
    if isinstance(callback.message, Message):
        try:
            await callback.message.edit_text(text, reply_markup=markup)
        except TelegramBadRequest as error:
            if "message is not modified" not in str(error):
                raise
    else:
        # The menu message is too old for the Bot API to give it to us.
        await callback.bot.send_message(callback.from_user.id, text, reply_markup=markup)


PROMPTS = {
    "text": lambda slot: (
        f"Send the new text for {SLOT_LABELS[slot]} (at most {ads.TEXT_LIMITS[slot]} characters)."
    ),
    "link": lambda slot: f"Send an https:// link for {SLOT_LABELS[slot]}, or - to remove it.",
    "image": lambda slot: (
        f"Send the image for {SLOT_LABELS[slot]} as a photo or as a file "
        f"(JPEG, PNG or WebP, at most {ads.MAX_IMAGE_BYTES // 1024} KB)."
    ),
}
PREVIEW_REFUSED = "Telegram cannot show this image here, but the Mini App still shows it."
IMAGE_EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
INPUT_STATES = {"text": AdInput.text, "link": AdInput.link, "image": AdInput.image}


async def _preview(
    bot: Bot, session: AsyncSession, chat_id: int, slot: str, ad: AdSlot
) -> str | None:
    """Send the ad to the admin; return an alert text when Telegram refuses it."""
    if slot == ads.EXAM_RESULT:
        # The admin's own UI language; no user row = the default language.
        ui_lang = await session.scalar(select(User.ui_lang).where(User.tg_user_id == chat_id))
        await bot.send_message(
            chat_id,
            f"Preview, under the exam result card:\n\n{render_ad_line(ad, ui_lang)}",
            link_preview_options=LinkPreviewOptions(is_disabled=True),
        )
        return None
    lines = [f"Preview: {SLOT_LABELS[slot]}"]
    lines += [html.escape(value) for value in (ad.text, ad.link_url) if value]
    caption = "\n".join(lines)
    if ad.image is not None:
        extension = IMAGE_EXTENSIONS.get(ad.image_content_type or "", "bin")
        file = BufferedInputFile(ad.image, filename=f"{slot}.{extension}")
        try:
            await bot.send_photo(chat_id, file, caption=caption)
        except TelegramBadRequest as error:
            # Telegram refuses some valid images as photos (e.g. a very wide
            # banner); the Mini App still shows them.
            logger.warning("Ad preview photo refused, sending a file: %s", error)
            try:
                await bot.send_document(chat_id, file, caption=caption)
            except TelegramBadRequest as file_error:
                logger.warning("Ad preview file refused: %s", file_error)
                return PREVIEW_REFUSED
    else:
        await bot.send_message(chat_id, caption)
    return None


async def handle_ads_callback(
    callback: CallbackQuery, session: AsyncSession, state: FSMContext, bot: Bot
) -> None:
    """Every "admin:ads..." button: overview, slot screen and slot actions."""
    if not is_admin(callback.from_user.id):
        return
    alert: str | None = None
    try:
        parts = (callback.data or "").split(":")
        if parts == ["admin", "ads"]:
            await state.clear()
            await _show(callback, *await _overview(session))
            return
        if parts == ["admin", "ads", "cancel"]:
            await state.clear()
            await _show(callback, "Cancelled.", None)
            return
        if len(parts) != 4 or parts[3] not in ads.SLOTS:
            return
        action, slot = parts[2], parts[3]
        try:
            alert = await _slot_action(callback, session, state, bot, action, slot)
        except ads.AdInputError as error:
            alert = str(error)
    finally:
        await callback.answer(alert, show_alert=alert is not None)


async def _slot_action(
    callback: CallbackQuery,
    session: AsyncSession,
    state: FSMContext,
    bot: Bot,
    action: str,
    slot: str,
) -> str | None:
    """Run one slot action; return a text for an alert, or None."""
    ad = await ads.load_slot(session, slot)
    if action == "toggle":
        await ads.set_enabled(session, slot, not (ad is not None and ad.enabled))
        await _show(callback, *await _overview(session))
    elif action == "slot":
        await state.clear()
        await _show(callback, *_slot_screen(slot, ad))
    elif action == "onoff":
        ad = await ads.set_enabled(session, slot, not (ad is not None and ad.enabled))
        await _show(callback, *_slot_screen(slot, ad))
    elif action == "noimage":
        ad = await ads.remove_image(session, slot)
        await _show(callback, *_slot_screen(slot, ad))
    elif action == "clear":
        ad = await ads.clear_slot(session, slot)
        await _show(callback, *_slot_screen(slot, ad))
    elif action == "preview":
        if not ads.has_content(ad):
            return "Nothing to preview: the slot is empty."
        return await _preview(bot, session, callback.from_user.id, slot, ad)
    elif action in INPUT_STATES:
        if action == "image" and slot not in ads.MINIAPP_SLOTS:
            return "Only the Mini App slots can have an image."
        await state.set_state(INPUT_STATES[action])
        await state.update_data(slot=slot)
        await bot.send_message(
            callback.from_user.id, PROMPTS[action](slot), reply_markup=CANCEL_KEYBOARD
        )
    return None


def _command_name(message: Message) -> str | None:
    """The command name without "/" and "@bot"; "" for a bare "/"; None for no command."""
    text = message.text or ""
    if not text.startswith("/"):
        return None
    words = text[1:].split(maxsplit=1)
    return words[0].split("@")[0].lower() if words else ""


def _is_other_command(message: Message) -> bool:
    name = _command_name(message)
    return name is not None and name != "cancel"


PROMPT_TEXTS = frozenset(prompt(slot) for prompt in PROMPTS.values() for slot in ads.SLOTS)


def _has_ad_cancel_button(message: Message) -> bool:
    markup = message.reply_markup
    return markup is not None and any(
        button.callback_data == CANCEL_CALLBACK for row in markup.inline_keyboard for button in row
    )


def _is_ad_input(message: Message) -> bool:
    """A private non-command message that is not a reply to another bot message
    (e.g. a /feedback prompt). A reply to a message of the ad step (the prompt
    or a refusal, both with the Cancel button) counts; so does a reply to the
    prompt text, in case Telegram leaves out the keyboard."""
    reply = message.reply_to_message
    return (
        message.chat.type == "private"
        and _command_name(message) is None
        and (reply is None or _has_ad_cancel_button(reply) or reply.text in PROMPT_TEXTS)
    )


async def reset_input_on_command(message: Message, state: FSMContext) -> None:
    """Any command but /cancel ends the input step, then goes to its own handler."""
    if is_admin(message.from_user.id if message.from_user else None):
        await state.clear()
    raise SkipHandler


async def _input_slot(message: Message, state: FSMContext) -> str | None:
    """The slot the admin is giving input for; None for anyone else."""
    if not is_admin(message.from_user.id if message.from_user else None):
        return None
    slot = (await state.get_data()).get("slot")
    return slot if slot in ads.SLOTS else None


async def _refuse(message: Message, reason: str) -> None:
    await message.answer(
        f"{html.escape(reason)}\nSend it again, or tap Cancel.", reply_markup=CANCEL_KEYBOARD
    )


async def _saved(message: Message, state: FSMContext, slot: str, ad: AdSlot) -> None:
    await state.clear()
    text, markup = _slot_screen(slot, ad)
    await message.answer(f"Saved.\n\n{text}", reply_markup=markup)


async def handle_text_input(message: Message, state: FSMContext, session: AsyncSession) -> None:
    """The admin sends the new ad text."""
    slot = await _input_slot(message, state)
    if slot is None:
        return
    if message.text is None:
        await _refuse(message, "Send the text as a message.")
        return
    try:
        ad = await ads.set_text(session, slot, message.text)
    except ads.AdInputError as error:
        await _refuse(message, str(error))
        return
    await _saved(message, state, slot, ad)


async def handle_link_input(message: Message, state: FSMContext, session: AsyncSession) -> None:
    """The admin sends the new link, or "-" to remove it."""
    slot = await _input_slot(message, state)
    if slot is None:
        return
    if message.text is None:
        await _refuse(message, "Send the link as a message.")
        return
    link = None if message.text.strip() == "-" else message.text
    try:
        ad = await ads.set_link(session, slot, link)
    except ads.AdInputError as error:
        await _refuse(message, str(error))
        return
    await _saved(message, state, slot, ad)


async def handle_image_input(
    message: Message, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    """The admin sends a photo or an image file; the bot downloads and stores it."""
    slot = await _input_slot(message, state)
    if slot is None:
        return
    file = message.photo[-1] if message.photo else message.document
    if file is None:
        await _refuse(message, "Send the image as a photo or as a file.")
        return
    try:
        if file.file_size is not None:
            ads.check_image_size(file.file_size)
        try:
            data = (await bot.download(file)).read()
        except TelegramBadRequest as error:
            # Telegram gives bots files up to 20 MB only; the size may be unknown before.
            if "too big" in str(error):
                raise ads.AdInputError(
                    f"The image is too big; the limit is {ads.MAX_IMAGE_BYTES // 1024} KB."
                ) from error
            raise ads.AdInputError("Telegram did not give the bot this file.") from error
        ad = await ads.set_image(session, slot, data)
    except ads.AdInputError as error:
        await _refuse(message, str(error))
        return
    await _saved(message, state, slot, ad)


async def handle_cancel_command(message: Message, state: FSMContext) -> None:
    """/cancel during an input step."""
    if await _input_slot(message, state) is None:
        return
    await state.clear()
    await message.answer("Cancelled.")


def register_admin_ads_handlers(router: Router) -> None:
    router.callback_query.register(handle_ads_callback, F.data.startswith(ADS_CALLBACK))
    router.message.register(reset_input_on_command, StateFilter(AdInput), _is_other_command)
    router.message.register(handle_cancel_command, Command("cancel"), StateFilter(AdInput))
    router.message.register(handle_text_input, AdInput.text, _is_ad_input)
    router.message.register(handle_link_input, AdInput.link, _is_ad_input)
    router.message.register(handle_image_input, AdInput.image, _is_ad_input)
