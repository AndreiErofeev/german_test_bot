"""Debug-only `/timetravel` command (issue #7): ages the caller's OWN
srs_state rows by N days so due-review behavior is demoable without waiting
days. Only ever touches the caller's own rows, so no admin gating is needed.
"""

from __future__ import annotations

from datetime import timedelta

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import SrsState
from backend.core.users import get_or_create_user

DEFAULT_DAYS = 1


async def handle_timetravel(
    message: Message, command: CommandObject, session: AsyncSession
) -> None:
    raw = (command.args or "").strip()
    try:
        days = int(raw) if raw else DEFAULT_DAYS
    except ValueError:
        days = DEFAULT_DAYS
    if days <= 0:
        days = DEFAULT_DAYS
    delta = timedelta(days=days)

    user = await get_or_create_user(session, message.from_user.id)
    await session.execute(
        update(SrsState)
        .where(SrsState.user_id == user.id)
        .values(
            due_at=SrsState.due_at - delta,
            last_reviewed_at=SrsState.last_reviewed_at - delta,
        )
    )
    await session.commit()

    due_now = await session.scalar(
        select(func.count())
        .select_from(SrsState)
        .where(SrsState.user_id == user.id, SrsState.due_at <= func.now())
    )
    await message.answer(f"⏩ Moved your reviews {days} day(s) into the past; due now: {due_now}")


def register_debug_handlers(router: Router) -> None:
    router.message.register(handle_timetravel, Command("timetravel"))
