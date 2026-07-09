"""The content seed command loads translations/explanations idempotently (issue #4b)."""

import json
from pathlib import Path

import pytest
from sqlalchemy import func, select

from backend.core.models import Explanation, Question, QuestionTranslation
from pipelines.seed import upsert_questions
from pipelines.seed_content import upsert_explanations, upsert_translations

QUESTIONS_PATH = Path(__file__).resolve().parent.parent / "content" / "questions.json"
TRANSLATIONS_PATH = Path(__file__).resolve().parent.parent / "content" / "translations.json"
EXPLANATIONS_PATH = Path(__file__).resolve().parent.parent / "content" / "explanations.json"


async def _seed_questions(session) -> None:
    catalog = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    await upsert_questions(session, catalog)


async def _count(session, model) -> int:
    return await session.scalar(select(func.count()).select_from(model))


async def test_translations_seed_is_idempotent(db_session):
    await _seed_questions(db_session)
    records = json.loads(TRANSLATIONS_PATH.read_text(encoding="utf-8"))

    inserted = await upsert_translations(db_session, records)
    assert inserted == 1380
    assert await _count(db_session, QuestionTranslation) == 1380

    # re-running upserts in place — no duplicates, still exactly 1380 rows
    await upsert_translations(db_session, records)
    assert await _count(db_session, QuestionTranslation) == 1380


async def test_explanations_seed_is_idempotent(db_session):
    await _seed_questions(db_session)
    records = json.loads(EXPLANATIONS_PATH.read_text(encoding="utf-8"))

    inserted = await upsert_explanations(db_session, records)
    assert inserted == 1840
    assert await _count(db_session, Explanation) == 1840

    # re-running upserts in place — no duplicates, still exactly 1840 rows
    await upsert_explanations(db_session, records)
    assert await _count(db_session, Explanation) == 1840


async def test_seed_populates_translation_and_explanation_content(db_session):
    await _seed_questions(db_session)
    translations = json.loads(TRANSLATIONS_PATH.read_text(encoding="utf-8"))
    explanations = json.loads(EXPLANATIONS_PATH.read_text(encoding="utf-8"))

    await upsert_translations(db_session, translations)
    await upsert_explanations(db_session, explanations)

    en_translation = await db_session.scalar(
        select(QuestionTranslation)
        .join(Question, QuestionTranslation.question_id == Question.id)
        .where(
            Question.scope == "general",
            Question.catalog_number == 1,
            QuestionTranslation.lang == "en",
        )
    )
    assert en_translation is not None
    assert len(en_translation.options) == 4
    assert en_translation.text.strip()

    de_explanation = await db_session.scalar(
        select(Explanation)
        .join(Question, Explanation.question_id == Question.id)
        .where(
            Question.scope == "general",
            Question.catalog_number == 1,
            Explanation.lang == "de",
        )
    )
    assert de_explanation is not None
    assert de_explanation.why.strip()
    assert de_explanation.hint.strip()


async def test_translations_coverage_guard_raises_on_unknown_question(db_session):
    await _seed_questions(db_session)
    bad_records = [
        {
            "scope": "general",
            "catalog_number": 999999,
            "lang": "en",
            "text": "nonexistent question",
            "options": ["a", "b", "c", "d"],
        }
    ]

    with pytest.raises(ValueError):
        await upsert_translations(db_session, bad_records)


async def test_explanations_coverage_guard_raises_on_unknown_question(db_session):
    await _seed_questions(db_session)
    bad_records = [
        {
            "scope": "general",
            "catalog_number": 999999,
            "lang": "de",
            "why": "nonexistent question",
            "hint": "n/a",
        }
    ]

    with pytest.raises(ValueError):
        await upsert_explanations(db_session, bad_records)
