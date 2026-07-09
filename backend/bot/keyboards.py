"""Inline keyboard builders shared by onboarding and practice handlers."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from backend.core.bundesland import BUNDESLAENDER
from backend.core.i18n import UI_LANG_LABELS, t

# Telegram won't clear an inline keyboard on edit unless you pass an *empty*
# markup object — omitting reply_markup (or passing None) leaves the old
# buttons attached.
EMPTY_KEYBOARD = InlineKeyboardMarkup(inline_keyboard=[])

TRANSLATION_LANG_CODES = ["en", "ru", "tr"]


def ui_lang_keyboard() -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(text=label, callback_data=f"onb:ui:{code}")
        for code, label in UI_LANG_LABELS.items()
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def translation_lang_keyboard(ui_lang: str) -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(text=UI_LANG_LABELS[code], callback_data=f"onb:tr:{code}")
        for code in TRANSLATION_LANG_CODES
    ]
    none_button = InlineKeyboardButton(text=t(ui_lang, "none"), callback_data="onb:tr:none")
    return InlineKeyboardMarkup(inline_keyboard=[buttons, [none_button]])


def bundesland_keyboard() -> InlineKeyboardMarkup:
    codes = list(BUNDESLAENDER.keys())
    buttons = [
        InlineKeyboardButton(text=BUNDESLAENDER[code][0], callback_data=f"onb:bl:{code}")
        for code in codes
    ]
    rows = [buttons[i : i + 4] for i in range(0, len(buttons), 4)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def continue_or_redo_keyboard(ui_lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t(ui_lang, "continue_practicing"), callback_data="onb:continue"
                ),
                InlineKeyboardButton(text=t(ui_lang, "redo_setup"), callback_data="onb:redo"),
            ]
        ]
    )


def answer_keyboard(question_id: int, ui_lang: str | None) -> InlineKeyboardMarkup:
    option_buttons = [
        InlineKeyboardButton(text=str(i), callback_data=f"ans:{question_id}:{i - 1}")
        for i in range(1, 5)
    ]
    stop_button = InlineKeyboardButton(text=t(ui_lang, "stop"), callback_data="stop")
    return InlineKeyboardMarkup(inline_keyboard=[option_buttons, [stop_button]])


def next_keyboard(ui_lang: str | None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=t(ui_lang, "next"), callback_data="next")]]
    )
