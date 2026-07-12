"""`/delete_me` command (issue #13, design §6): GDPR-style full erasure with
confirmation.

On "Yes", the user's row is deleted; ``attempts``, ``srs_state``,
``exam_sessions`` and ``feedback`` all cascade at the DB level (each FK is
``ON DELETE CASCADE`` on ``user_id`` - see backend.core.models and their
migrations), so a single ``DELETE FROM users`` removes every row of theirs
everywhere. On "No", nothing changes. A returning (deleted) user who talks
to the bot again just gets fresh onboarding via the normal
``get_or_create_user`` bare-row path - no special-casing needed here.

A duplicate "Yes" tap is a no-op twice over: the row lookup (a plain select
- deliberately NOT ``get_or_create_user``, which would resurrect a bare row
just to delete it) misses once the delete has committed, and for a racing
duplicate the ``try_edit`` test-and-set (the package's usual idempotency
guard) blocks the second delete.
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.bot.editing import try_edit
from backend.bot.keyboards import EMPTY_KEYBOARD
from backend.core.i18n import t
from backend.core.models import User
from backend.core.users import get_or_create_user


def delete_confirm_keyboard(ui_lang: str | None) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text=t(ui_lang, "yes"), callback_data="delme:yes"),
                InlineKeyboardButton(text=t(ui_lang, "no"), callback_data="delme:no"),
            ]
        ]
    )


async def handle_delete_me_command(message: Message, session: AsyncSession) -> None:
    user = await get_or_create_user(session, message.from_user.id)
    await message.answer(
        t(user.ui_lang, "delete_confirm_prompt"),
        reply_markup=delete_confirm_keyboard(user.ui_lang),
    )


async def handle_delete_confirm_yes(callback: CallbackQuery, session: AsyncSession) -> None:
    result = await session.execute(select(User).where(User.tg_user_id == callback.from_user.id))
    user = result.scalar_one_or_none()
    if user is None:  # duplicate tap: already deleted, nothing to do
        await callback.answer()
        return
    applied = await try_edit(
        callback.message.edit_text(t(user.ui_lang, "delete_done"), reply_markup=EMPTY_KEYBOARD)
    )
    if applied:  # a racing duplicate tap must not run a second delete
        await session.delete(user)
        await session.commit()
    await callback.answer()


async def handle_delete_confirm_no(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await get_or_create_user(session, callback.from_user.id)
    await try_edit(
        callback.message.edit_text(
            t(user.ui_lang, "delete_cancelled"), reply_markup=EMPTY_KEYBOARD
        )
    )
    await callback.answer()


def register_delete_me_handlers(router: Router) -> None:
    router.message.register(handle_delete_me_command, Command("delete_me"))
    router.callback_query.register(handle_delete_confirm_yes, F.data == "delme:yes")
    router.callback_query.register(handle_delete_confirm_no, F.data == "delme:no")
