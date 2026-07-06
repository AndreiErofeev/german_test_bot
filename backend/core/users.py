"""User lookup/creation shared by onboarding and practice handlers."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import User


async def get_or_create_user(session: AsyncSession, tg_user_id: int) -> User:
    """Fetch the user by their Telegram id, creating a bare row on first sight.

    A bare row (all onboarding fields ``None``) is what tells ``/start`` to
    begin the onboarding flow at step 1.
    """
    result = await session.execute(select(User).where(User.tg_user_id == tg_user_id))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(tg_user_id=tg_user_id)
        session.add(user)
        await session.commit()
        await session.refresh(user)
    return user
