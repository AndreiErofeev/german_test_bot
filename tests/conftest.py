import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import backend.core.models  # noqa: F401  (register ORM models on Base.metadata)
from backend.api.main import create_app
from backend.core.config import get_settings
from backend.core.db import Base
from backend.core.models import (
    AdSlot,
    Attempt,
    ExamSession,
    Explanation,
    Question,
    QuestionTranslation,
    SrsState,
    SupportThread,
    User,
)


@pytest.fixture
def app():
    application = create_app()
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# --- Database fixtures --------------------------------------------------------
# A fresh engine per test keeps asyncpg connections bound to that test's event
# loop (pytest-asyncio creates one loop per test), avoiding cross-loop errors.
# The schema is created if missing so DB tests run whether or not Alembic ran.


@pytest.fixture
async def db_engine():
    engine = create_async_engine(get_settings().database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # FK order: attempts/translations/explanations/srs_state/exam_sessions
        # reference users/questions.
        await conn.execute(delete(Attempt))
        await conn.execute(delete(QuestionTranslation))
        await conn.execute(delete(Explanation))
        await conn.execute(delete(SrsState))
        await conn.execute(delete(ExamSession))
        await conn.execute(delete(Question))
        await conn.execute(delete(User))
        await conn.execute(delete(SupportThread))
        await conn.execute(delete(AdSlot))
    yield engine
    await engine.dispose()


@pytest.fixture
def db_sessionmaker(db_engine):
    return async_sessionmaker(db_engine, expire_on_commit=False)


@pytest.fixture
async def db_session(db_sessionmaker):
    async with db_sessionmaker() as session:
        yield session
