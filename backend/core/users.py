"""User lookup/creation shared by onboarding and practice handlers."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import User


async def get_or_create_user(session: AsyncSession, tg_user_id: int) -> User:
    """Fetch the user by their Telegram id, creating a bare row on first sight.

    A bare row (all onboarding fields ``None``) is what tells ``/start`` to
    begin the onboarding flow at step 1.

    Creation is ``INSERT .. ON CONFLICT DO NOTHING`` + re-select: two
    concurrent first-contact updates both SELECT-miss before either INSERT
    commits, and a plain INSERT would kill the loser with an IntegrityError.
    """
    result = await session.execute(select(User).where(User.tg_user_id == tg_user_id))
    user = result.scalar_one_or_none()
    if user is not None:
        return user

    stmt = (
        pg_insert(User)
        .values(tg_user_id=tg_user_id)
        .on_conflict_do_nothing(index_elements=["tg_user_id"])
    )
    await session.execute(stmt)
    await session.commit()

    result = await session.execute(select(User).where(User.tg_user_id == tg_user_id))
    return result.scalar_one()
