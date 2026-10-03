"""Inline keyboard builders shared by onboarding, practice and exam handlers."""

from __future__ import annotations

from urllib.parse import quote

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from backend.core.bundesland import BUNDESLAENDER
from backend.core.exam import ExamResult
from backend.core.i18n import UI_LANG_LABELS, t
from backend.core.reminders import REMINDER_HOUR_CHOICES


def _dashboard_button(ui_lang: str | None, webapp_url: str) -> InlineKeyboardButton | None:
    """Shared "open dashboard" web_app button, only shown when the Mini App
    is deployed (``webapp_url`` set) - same gating pattern as /stats.
    """
    if not webapp_url:
        return None
    return InlineKeyboardButton(
        text=t(ui_lang, "open_dashboard"), web_app=WebAppInfo(url=webapp_url)
    )

# Telegram won't clear an inline keyboard on edit unless you pass an *empty*
# markup object — omitting reply_markup (or passing None) leaves the old
# buttons attached.
EMPTY_KEYBOARD = InlineKeyboardMarkup(inline_keyboard=[])

TRANSLATION_LANG_CODES = ["en", "ru", "tr"]


# Callback prefix for the language/Bundesland keyboards: "onb" = onboarding
# (ends by serving a question), "set" = /language or /land (QA 2026-10-02
# #5: change only that setting, no question).
def ui_lang_keyboard(prefix: str = "onb") -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(text=label, callback_data=f"{prefix}:ui:{code}")
        for code, label in UI_LANG_LABELS.items()
    ]
    rows = [buttons[i : i + 2] for i in range(0, len(buttons), 2)]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def translation_lang_keyboard(ui_lang: str, prefix: str = "onb") -> InlineKeyboardMarkup:
    buttons = [
        InlineKeyboardButton(text=UI_LANG_LABELS[code], callback_data=f"{prefix}:tr:{code}")
        for code in TRANSLATION_LANG_CODES
    ]
    none_button = InlineKeyboardButton(
        text=t(ui_lang, "none"), callback_data=f"{prefix}:tr:none"
    )
    return InlineKeyboardMarkup(inline_keyboard=[buttons, [none_button]])


def bundesland_keyboard(prefix: str = "onb") -> InlineKeyboardMarkup:
    codes = list(BUNDESLAENDER.keys())
    buttons = [
        InlineKeyboardButton(text=BUNDESLAENDER[code][0], callback_data=f"{prefix}:bl:{code}")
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


def answer_keyboard(question_id: int, ui_lang: str | None, perm: str) -> InlineKeyboardMarkup:
    """``perm`` (issue #15) maps each button's display position to the
    catalog index of the option shown there (identity "0123" for
    never-shuffle placeholder questions) - it rides along in the callback
    data so the reveal can be recomputed from the callback alone, in
    display order, without a DB round trip.
    """
    option_buttons = [
        InlineKeyboardButton(
            text=str(i), callback_data=f"ans:{question_id}:{perm[i - 1]}:{perm}"
        )
        for i in range(1, 5)
    ]
    stop_button = InlineKeyboardButton(text=t(ui_lang, "stop"), callback_data="stop")
    return InlineKeyboardMarkup(inline_keyboard=[option_buttons, [stop_button]])


def next_keyboard(ui_lang: str | None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=t(ui_lang, "next"), callback_data="next")]]
    )


def why_next_keyboard(question_id: int, ui_lang: str | None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t(ui_lang, "why"), callback_data=f"why:{question_id}"
                ),
                InlineKeyboardButton(text=t(ui_lang, "next"), callback_data="next"),
            ]
        ]
    )


def exam_answer_keyboard(
    session_id: int, index: int, ui_lang: str | None, perm: str
) -> InlineKeyboardMarkup:
    """4 option buttons, no stop/next/reveal — exam mode has no mid-exam
    chrome. ``ui_lang`` is unused today (kept for signature parity with
    ``answer_keyboard``); the option labels are plain numerals. ``perm``
    (issue #15) maps each button's display position to the catalog index of
    the option shown there; unlike ``answer_keyboard`` it doesn't need to
    ride along in the callback data since exam mode never reveals (scoring
    only needs the catalog index the tapped button already carries).
    """
    del ui_lang
    option_buttons = [
        InlineKeyboardButton(
            text=str(i), callback_data=f"exam:{session_id}:{index}:{perm[i - 1]}"
        )
        for i in range(1, 5)
    ]
    return InlineKeyboardMarkup(inline_keyboard=[option_buttons])


def exam_framing_keyboard(ui_lang: str | None) -> InlineKeyboardMarkup:
    """Pre-exam confirm (issue #18, UX review F2): Start draws the exam and
    anchors the clock; Abbrechen creates nothing.
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t(ui_lang, "exam_start_button"), callback_data="examstart:go"
                ),
                InlineKeyboardButton(
                    text=t(ui_lang, "exam_cancel_button"), callback_data="examstart:cancel"
                ),
            ]
        ]
    )


def exam_result_keyboard(
    bot_username: str,
    result: ExamResult,
    ui_lang: str | None,
    webapp_url: str = "",
    exam_session_id: int | None = None,
) -> InlineKeyboardMarkup:
    """Share button using Telegram's native share sheet (the growth loop):
    the URL opens `t.me/share/url`, pre-filled with a summary + the bot's
    deep link, no inline-mode handler needed. A "Dashboard" web_app button
    joins it in the same row when the Mini App is deployed, and a "review
    mistakes" button (issue #22) joins it too when the exam had any missed
    questions - it starts the paginated review at page 0 of
    ``exam_session_id``.
    """
    deep_link = f"https://t.me/{bot_username}"
    status = "bestanden" if result.passed else "nicht bestanden"
    share_text = (
        f"Ich habe {result.score}/33 im Einbürgerungstest erreicht ({status})! "
        f"Versuch's auch: {deep_link}"
    )
    share_url = (
        f"https://t.me/share/url?url={quote(deep_link, safe='')}"
        f"&text={quote(share_text, safe='')}"
    )
    row = [InlineKeyboardButton(text=t(ui_lang, "share_result"), url=share_url)]
    dashboard_button = _dashboard_button(ui_lang, webapp_url)
    if dashboard_button is not None:
        row.append(dashboard_button)
    if result.missed and exam_session_id is not None:
        row.append(
            InlineKeyboardButton(
                text=t(ui_lang, "exam_review_button"),
                callback_data=f"examrev:{exam_session_id}:0",
            )
        )
    return InlineKeyboardMarkup(inline_keyboard=[row])


def exam_review_keyboard(
    exam_session_id: int, next_page: int, ui_lang: str | None
) -> InlineKeyboardMarkup:
    """[Weiter] on a review page (issue #22): advances to ``next_page`` of
    the same session's paginated review. The last page carries no keyboard
    at all (built by the caller, not here).
    """
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=t(ui_lang, "next"), callback_data=f"examrev:{exam_session_id}:{next_page}"
                )
            ]
        ]
    )


def no_more_questions_keyboard(ui_lang: str | None, webapp_url: str) -> InlineKeyboardMarkup | None:
    """Practice dead-end (F5): an "open dashboard" button when the Mini App
    is deployed, otherwise no keyboard at all (the CTA to /exam is textual).
    """
    dashboard_button = _dashboard_button(ui_lang, webapp_url)
    if dashboard_button is None:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[dashboard_button]])


def reminder_keyboard(ui_lang: str | None) -> InlineKeyboardMarkup:
    """One button per fixed hour choice (design controller resolution #4: no
    free-text time parsing) plus an "off" button to opt out.
    """
    buttons = [
        InlineKeyboardButton(text=f"{hour:02d}:00", callback_data=f"rem:set:{hour}")
        for hour in REMINDER_HOUR_CHOICES
    ]
    rows = [buttons[i : i + 3] for i in range(0, len(buttons), 3)]
    rows.append([InlineKeyboardButton(text=t(ui_lang, "reminder_off"), callback_data="rem:off")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
