"""Load content/questions.json into the ``questions`` table, idempotently.

Re-runnable: rows are upserted on the natural key (scope, catalog_number), so
running it again after a catalog update refreshes text/options/answers in place
without creating duplicates. Run after `alembic upgrade head`:

    python -m pipelines.seed
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import AsyncSessionLocal, engine
from backend.core.models import Question

CATALOG_PATH = Path(__file__).resolve().parent.parent / "content" / "questions.json"

# columns refreshed when a row already exists (everything but the natural key)
_MUTABLE = (
    "text_de",
    "options",
    "correct_index",
    "topic",
    "image_path",
    "image_credit",
    "catalog_version",
)


def _rows(catalog: dict) -> list[dict]:
    rows = []
    for q in catalog["questions"]:
        rows.append(
            {
                "catalog_number": q["catalog_number"],
                "scope": q["scope"],
                "text_de": q["text_de"],
                "options": q["options"],
                "correct_index": q["correct_index"],
                "topic": q.get("topic"),
                "image_path": q.get("image"),
                "image_credit": q.get("image_credit"),
                "catalog_version": q["catalog_version"],
            }
        )
    return rows


async def upsert_questions(session: AsyncSession, catalog: dict) -> int:
    rows = _rows(catalog)
    stmt = insert(Question).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=["scope", "catalog_number"],
        set_={col: getattr(stmt.excluded, col) for col in _MUTABLE},
    )
    await session.execute(stmt)
    await session.commit()
    return len(rows)


async def seed_from_file(path: Path = CATALOG_PATH) -> int:
    catalog = json.loads(path.read_text(encoding="utf-8"))
    async with AsyncSessionLocal() as session:
        return await upsert_questions(session, catalog)


async def _main() -> None:
    count = await seed_from_file()
    print(f"seeded/updated {count} questions from {CATALOG_PATH}")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
