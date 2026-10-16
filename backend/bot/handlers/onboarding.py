"""`/start` onboarding: three inline-button steps (UI language ->
translation language -> Bundesland) stored on the user row (design §6).

The next step is derived purely from which columns are still ``None`` — no
separate FSM storage needed. A returning, fully-onboarded user is offered
continue-or-redo instead of a silent reset.

All in-place edits go through ``try_edit`` so duplicate callback deliveries
(double-tap, redelivery) are no-ops instead of crashes; the step-storing
writes themselves are naturally idempotent (re-setting the same value).
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from backend.bot.editing import try_edit
from backend.bot.handlers.practice import send_question
from backend.bot.keyboards import (
    EMPTY_KEYBOARD,
    TRANSLATION_LANG_CODES,
    bundesland_keyboard,
    continue_or_redo_keyboard,
    translation_lang_keyboard,
    ui_lang_keyboard,
)
from backend.core.bundesland import BUNDESLAENDER
from backend.core.i18n import CHOOSE_UI_LANG_PROMPT, UI_LANG_LABELS, t, welcome_lang
from backend.core.models import User
from backend.core.users import get_or_create_user

TRANSLATION_LANG_VALUES = {*TRANSLATION_LANG_CODES, "none"}

# Callback prefix of the /language and /land keyboards (QA 2026-10-02 #5):
# same steps as onboarding ("onb"), but they change only that setting and
# end with a "saved" note instead of serving a question.
SETTINGS_PREFIX = "set"


def _is_onboarded(user: User) -> bool:
    return None not in (user.ui_lang, user.translation_lang, user.bundesland)


async def _confirm_saved(callback: CallbackQuery, user: User) -> None:
    await try_edit(
        callback.message.edit_text(t(user.ui_lang, "settings_saved"), reply_markup=EMPTY_KEYBOARD)
    )
    await callback.answer()


async def _send_current_step(target: Message, user: User, *, welcome: bool = False) -> None:
    if user.ui_lang is None:
        prompt = CHOOSE_UI_LANG_PROMPT
        if welcome:
            client_code = target.from_user.language_code if target.from_user else None
            prompt = f"{t(welcome_lang(client_code), 'welcome_new')}\n\n{prompt}"
        await target.answer(prompt, reply_markup=ui_lang_keyboard())
    elif user.translation_lang is None:
        await target.answer(
            t(user.ui_lang, "choose_translation_lang"),
            reply_markup=translation_lang_keyboard(user.ui_lang),
        )
    elif user.bundesland is None:
        await target.answer(
            t(user.ui_lang, "choose_bundesland"), reply_markup=bundesland_keyboard()
        )
    else:
        await target.answer(
            t(user.ui_lang, "welcome_back"), reply_markup=continue_or_redo_keyboard(user.ui_lang)
        )


async def handle_start(message: Message, session: AsyncSession) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    await _send_current_step(message, user, welcome=True)


async def handle_ui_lang_chosen(callback: CallbackQuery, session: AsyncSession) -> None:
    prefix, _, lang = callback.data.split(":", 2)
    if lang not in UI_LANG_LABELS:
        await callback.answer()
        return
    user = await get_or_create_user(session, callback.from_user.id)
    user.ui_lang = lang
    await session.commit()
    await try_edit(
        callback.message.edit_text(
            t(lang, "choose_translation_lang"),
            reply_markup=translation_lang_keyboard(lang, prefix),
        )
    )
    await callback.answer()


async def handle_translation_lang_chosen(callback: CallbackQuery, session: AsyncSession) -> None:
    prefix, _, lang = callback.data.split(":", 2)
    if lang not in TRANSLATION_LANG_VALUES:
        await callback.answer()
        return
    user = await get_or_create_user(session, callback.from_user.id)
    user.translation_lang = lang
    await session.commit()
    if prefix == SETTINGS_PREFIX:  # /language ends here
        await _confirm_saved(callback, user)
        return
    await try_edit(
        callback.message.edit_text(
            t(user.ui_lang, "choose_bundesland"), reply_markup=bundesland_keyboard()
        )
    )
    await callback.answer()


async def handle_bundesland_chosen(callback: CallbackQuery, session: AsyncSession) -> None:
    prefix, _, code = callback.data.split(":", 2)
    if code not in BUNDESLAENDER:
        await callback.answer()
        return
    user = await get_or_create_user(session, callback.from_user.id)
    user.bundesland = code
    await session.commit()
    if prefix == SETTINGS_PREFIX:  # /land: no new question
        await _confirm_saved(callback, user)
        return
    # Orientation line (QW3): one localized line telling a first-time user
    # how to answer, ahead of the first question that follows.
    setup_text = f"{t(user.ui_lang, 'setup_done')}\n\n{t(user.ui_lang, 'practice_orientation')}"
    applied = await try_edit(
        callback.message.edit_text(setup_text, reply_markup=EMPTY_KEYBOARD)
    )
    if applied:  # a duplicate tap must not serve a second first-question
        await send_question(callback.message, session, user)
    await callback.answer()


async def handle_continue_practicing(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await get_or_create_user(session, callback.from_user.id)
    cleared = await try_edit(callback.message.edit_reply_markup(reply_markup=EMPTY_KEYBOARD))
    if cleared:  # a duplicate tap must not serve a second question
        await send_question(callback.message, session, user)
    await callback.answer()


async def handle_language_command(message: Message, session: AsyncSession) -> None:
    """`/language` (issue #13, design §6): re-runs the UI-language ->
    translation-language steps with onboarding's prompts. For an onboarded
    user the buttons carry the `set:` prefix, so the flow stops after the
    translation language: no Bundesland step, no question (QA 2026-10-02
    #5). A user not yet onboarded gets onboarding's own buttons.
    """
    user = await get_or_create_user(session, message.from_user.id)
    prefix = SETTINGS_PREFIX if _is_onboarded(user) else "onb"
    await message.answer(CHOOSE_UI_LANG_PROMPT, reply_markup=ui_lang_keyboard(prefix))


async def handle_land_command(message: Message, session: AsyncSession) -> None:
    """`/land` (issue #13, design §6): re-runs just the Bundesland step.
    For an onboarded user it only stores the new Bundesland and sends no
    question (QA 2026-10-02 #5); otherwise it is onboarding's own step.
    """
    user = await get_or_create_user(session, message.from_user.id)
    prefix = SETTINGS_PREFIX if _is_onboarded(user) else "onb"
    await message.answer(
        t(user.ui_lang, "choose_bundesland"), reply_markup=bundesland_keyboard(prefix)
    )


async def handle_redo_setup(callback: CallbackQuery) -> None:
    # Nothing is cleared here: existing ui_lang/translation_lang/bundesland
    # values are only overwritten when their step is answered again, so an
    # abandoned redo leaves the user's working setup fully intact.
    await try_edit(
        callback.message.edit_text(CHOOSE_UI_LANG_PROMPT, reply_markup=ui_lang_keyboard())
    )
    await callback.answer()


def register_onboarding_handlers(router: Router) -> None:
    router.message.register(handle_start, CommandStart())
    router.message.register(handle_language_command, Command("language"))
    router.message.register(handle_land_command, Command("land"))
    for prefix in ("onb", SETTINGS_PREFIX):
        router.callback_query.register(handle_ui_lang_chosen, F.data.startswith(f"{prefix}:ui:"))
        router.callback_query.register(
            handle_translation_lang_chosen, F.data.startswith(f"{prefix}:tr:")
        )
        router.callback_query.register(
            handle_bundesland_chosen, F.data.startswith(f"{prefix}:bl:")
        )
    router.callback_query.register(handle_continue_practicing, F.data == "onb:continue")
    router.callback_query.register(handle_redo_setup, F.data == "onb:redo")
