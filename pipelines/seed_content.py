"""Load content/translations.json and content/explanations.json, idempotently.

Requires questions to already be seeded (run `python -m pipelines.seed` first) —
each record is resolved from its natural key (scope, catalog_number) to a
questions.id via FK. Re-runnable: rows are upserted on (question_id, lang), so
running it again after a content update refreshes text/options/why/hint in
place without creating duplicates. Run after `pipelines.seed`:

    python -m pipelines.seed_content
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.db import AsyncSessionLocal, engine
from backend.core.models import Explanation, Question, QuestionTranslation

TRANSLATIONS_PATH = Path(__file__).resolve().parent.parent / "content" / "translations.json"
EXPLANATIONS_PATH = Path(__file__).resolve().parent.parent / "content" / "explanations.json"

_TRANSLATION_MUTABLE = ("text", "options")
_EXPLANATION_MUTABLE = ("why", "hint")


async def _question_id_map(session: AsyncSession) -> dict[tuple[str, int], int]:
    rows = await session.execute(select(Question.scope, Question.catalog_number, Question.id))
    return {(scope, catalog_number): question_id for scope, catalog_number, question_id in rows}


def _resolve_question_id(question_ids: dict[tuple[str, int], int], record: dict) -> int:
    key = (record["scope"], record["catalog_number"])
    if key not in question_ids:
        raise ValueError(f"content references unknown question (scope, catalog_number): {key}")
    return question_ids[key]


async def upsert_translations(session: AsyncSession, records: list[dict]) -> int:
    question_ids = await _question_id_map(session)
    rows = [
        {
            "question_id": _resolve_question_id(question_ids, r),
            "lang": r["lang"],
            "text": r["text"],
            "options": r["options"],
        }
        for r in records
    ]
    stmt = insert(QuestionTranslation).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=["question_id", "lang"],
        set_={col: getattr(stmt.excluded, col) for col in _TRANSLATION_MUTABLE},
    )
    await session.execute(stmt)
    await session.commit()
    return len(rows)


async def upsert_explanations(session: AsyncSession, records: list[dict]) -> int:
    question_ids = await _question_id_map(session)
    rows = [
        {
            "question_id": _resolve_question_id(question_ids, r),
            "lang": r["lang"],
            "why": r["why"],
            "hint": r["hint"],
        }
        for r in records
    ]
    stmt = insert(Explanation).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=["question_id", "lang"],
        set_={col: getattr(stmt.excluded, col) for col in _EXPLANATION_MUTABLE},
    )
    await session.execute(stmt)
    await session.commit()
    return len(rows)


async def seed_content_from_files(
    translations_path: Path = TRANSLATIONS_PATH,
    explanations_path: Path = EXPLANATIONS_PATH,
) -> tuple[int, int]:
    translations = json.loads(translations_path.read_text(encoding="utf-8"))
    explanations = json.loads(explanations_path.read_text(encoding="utf-8"))
    async with AsyncSessionLocal() as session:
        translation_count = await upsert_translations(session, translations)
        explanation_count = await upsert_explanations(session, explanations)
    return translation_count, explanation_count


async def _main() -> None:
    translation_count, explanation_count = await seed_content_from_files()
    print(f"seeded/updated {translation_count} translations from {TRANSLATIONS_PATH}")
    print(f"seeded/updated {explanation_count} explanations from {EXPLANATIONS_PATH}")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
