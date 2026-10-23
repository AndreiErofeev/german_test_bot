"""Alembic migrations, run against a scratch database so the shared test DB is untouched."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from backend.core.config import get_settings

ROOT = Path(__file__).resolve().parent.parent
SCRATCH_DB = "german_test_bot_migration_test"


def _alembic(database_url: str, *args: str) -> None:
    env = {**os.environ, "DATABASE_URL": database_url}
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


@pytest.fixture
async def scratch_url():
    base = make_url(get_settings().database_url)
    admin = create_async_engine(base, isolation_level="AUTOCOMMIT")
    async with admin.connect() as conn:
        await conn.execute(text(f'DROP DATABASE IF EXISTS "{SCRATCH_DB}"'))
        await conn.execute(text(f'CREATE DATABASE "{SCRATCH_DB}"'))
    url = base.set(database=SCRATCH_DB).render_as_string(hide_password=False)
    yield url
    async with admin.connect() as conn:
        await conn.execute(text(f'DROP DATABASE IF EXISTS "{SCRATCH_DB}" WITH (FORCE)'))
    await admin.dispose()


async def _user_columns(url: str) -> dict[str, tuple[str, str | None]]:
    engine = create_async_engine(url)
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT column_name, is_nullable, column_default "
                "FROM information_schema.columns WHERE table_name = 'users'"
            )
        )
        columns = {name: (nullable, default) for name, nullable, default in rows}
    await engine.dispose()
    return columns


async def test_migration_replaces_auto_unmark_correct_with_auto_unmark_learned_on_by_default(
    scratch_url,
):
    _alembic(scratch_url, "upgrade", "0017")
    engine = create_async_engine(scratch_url)
    async with engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO users (tg_user_id, auto_unmark_correct) VALUES (1, false), (2, true)")
        )
    await engine.dispose()

    _alembic(scratch_url, "upgrade", "head")

    columns = await _user_columns(scratch_url)
    assert "auto_unmark_correct" not in columns
    assert columns["auto_unmark_learned"] == ("NO", "true")
    engine = create_async_engine(scratch_url)
    async with engine.connect() as conn:
        values = (
            (await conn.execute(text("SELECT auto_unmark_learned FROM users ORDER BY tg_user_id")))
            .scalars()
            .all()
        )
    await engine.dispose()
    assert values == [True, True]


async def test_migration_downgrade_restores_auto_unmark_correct_on_by_default(scratch_url):
    _alembic(scratch_url, "upgrade", "head")
    assert "auto_unmark_learned" in await _user_columns(scratch_url)

    _alembic(scratch_url, "downgrade", "0017")

    columns = await _user_columns(scratch_url)
    assert "auto_unmark_learned" not in columns
    assert columns["auto_unmark_correct"] == ("NO", "true")
