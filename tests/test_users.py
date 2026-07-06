"""backend.core.users.get_or_create_user: first-sight creation, reuse, and
the concurrent-first-contact race (two updates from a brand-new user landing
at once must both get the same row, not an IntegrityError).
"""

import asyncio

from sqlalchemy import func, select

from backend.core.models import User
from backend.core.users import get_or_create_user


async def test_creates_bare_user_on_first_sight(db_session):
    user = await get_or_create_user(db_session, tg_user_id=42)

    assert user.tg_user_id == 42
    assert user.ui_lang is None
    assert user.translation_lang is None
    assert user.bundesland is None


async def test_returns_existing_user_on_second_call(db_session):
    first = await get_or_create_user(db_session, tg_user_id=42)
    second = await get_or_create_user(db_session, tg_user_id=42)

    assert second.id == first.id


async def test_concurrent_first_contact_does_not_raise(db_sessionmaker, db_session):
    # Two updates from the same brand-new user processed concurrently: both
    # SELECTs miss before either INSERT commits, so without an upsert the
    # loser dies with IntegrityError.
    async def _one_update() -> int:
        async with db_sessionmaker() as session:
            user = await get_or_create_user(session, tg_user_id=42)
            return user.id

    ids = await asyncio.gather(_one_update(), _one_update())

    assert ids[0] == ids[1]
    count = (
        await db_session.execute(select(func.count()).where(User.tg_user_id == 42))
    ).scalar_one()
    assert count == 1


async def test_losing_the_first_contact_race_returns_the_winners_row(db_sessionmaker):
    # Deterministic loser path (gather timing rarely interleaves the two
    # SELECTs before either INSERT locally): session A inserts the user but
    # holds its transaction open, so B's SELECT misses (READ COMMITTED) and
    # B's INSERT blocks on the unique index; when A commits, B *is* the race
    # loser — it must come back with A's row, not an IntegrityError.
    async with db_sessionmaker() as session_a, db_sessionmaker() as session_b:
        session_a.add(User(tg_user_id=42))
        await session_a.flush()  # INSERT sent, lock held, not yet visible to B

        loser = asyncio.ensure_future(get_or_create_user(session_b, tg_user_id=42))
        await asyncio.sleep(0.1)  # let B's SELECT miss and its INSERT block on A
        await session_a.commit()
        user = await loser

        assert user.tg_user_id == 42
