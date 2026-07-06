"""The seed command loads the catalog into Postgres idempotently (issue #3)."""

import json
from pathlib import Path

from sqlalchemy import func, select

from backend.core.models import Question
from pipelines.seed import upsert_questions

CATALOG_PATH = Path(__file__).resolve().parent.parent / "content" / "questions.json"


async def _count(session) -> int:
    return await session.scalar(select(func.count()).select_from(Question))


async def test_seed_is_idempotent(db_session):
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))

    inserted = await upsert_questions(db_session, catalog)
    assert inserted == 460
    assert await _count(db_session) == 460

    # re-running upserts in place — no duplicates, still exactly 460 rows
    await upsert_questions(db_session, catalog)
    assert await _count(db_session) == 460


async def test_seed_populates_answerable_questions(db_session):
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    await upsert_questions(db_session, catalog)

    q1 = await db_session.scalar(
        select(Question).where(Question.scope == "general", Question.catalog_number == 1)
    )
    assert q1 is not None
    assert len(q1.options) == 4
    assert 0 <= q1.correct_index <= 3
    assert q1.text_de.strip()

    # at least one image-based question made it in with a stored path
    with_image = await db_session.scalar(
        select(func.count()).select_from(Question).where(Question.image_path.is_not(None))
    )
    assert with_image > 0
