"""GET /api/questions/{id} debug endpoint (issue #3 acceptance criterion;
`?lang=` translation payload added in issue #6; `?lang=` explanation payload
added in issue #8; auth-gated behind an authed Mini App session in issue #25,
same as dashboard.py/practice.py/exam.py)."""

import pytest

from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.models import Explanation, Question, QuestionTranslation
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data


@pytest.fixture
def fake_bot_token(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", FAKE_BOT_TOKEN)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _auth_headers(**kwargs) -> dict:
    return {"Authorization": f"tma {build_init_data(**kwargs)}"}


async def _seed_one(db_session, **overrides) -> Question:
    defaults = dict(
        catalog_number=1,
        scope="general",
        text_de="Welche Farben hat die deutsche Flagge?",
        options=["Schwarz-Rot-Gold", "Blau-Weiß", "Grün-Weiß-Rot", "Schwarz-Rot-Grün"],
        correct_index=0,
        topic=None,
        image_path="images/general_021.png",
        image_credit=None,
        catalog_version="2025-05-07",
    )
    defaults.update(overrides)
    question = Question(**defaults)
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    return question


async def _seed_translation(db_session, question: Question, **overrides) -> QuestionTranslation:
    defaults = dict(
        question_id=question.id,
        lang="ru",
        text="Какие цвета у немецкого флага?",
        options=[
            "Черно-красно-золотой",
            "Сине-белый",
            "Зелено-бело-красный",
            "Черно-красно-зеленый",
        ],
    )
    defaults.update(overrides)
    translation = QuestionTranslation(**defaults)
    db_session.add(translation)
    await db_session.commit()
    await db_session.refresh(translation)
    return translation


async def _seed_explanation(db_session, question: Question, **overrides) -> Explanation:
    defaults = dict(
        question_id=question.id,
        lang="ru",
        why="Потому что чёрно-красно-золотой — цвета флага Германии.",
        hint="Чёрно-красно-золотой снизу вверх, как флаг.",
    )
    defaults.update(overrides)
    explanation = Explanation(**defaults)
    db_session.add(explanation)
    await db_session.commit()
    await db_session.refresh(explanation)
    return explanation


async def test_get_question_requires_auth(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    # Issue #25: an unauthenticated caller must not be able to read
    # correct_index (or anything else) for an arbitrary question id.
    # `fake_bot_token` is required, not incidental: `_validated_init_data`
    # raises 503 when no bot token is configured *before* it checks the
    # Authorization header, so without it this test would assert 401 only on
    # a machine whose .env happens to carry a real-shaped token.
    question = await _seed_one(db_session)

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}")

    assert response.status_code == 401


async def test_get_question_returns_row_with_image(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    question = await _seed_one(db_session)

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}", headers=_auth_headers())

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == question.id
    assert body["scope"] == "general"
    assert len(body["options"]) == 4
    assert body["correct_index"] == 0
    assert body["image"] == "images/general_021.png"  # image reference is exposed


async def test_get_missing_question_returns_404(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get("/api/questions/999999", headers=_auth_headers())

    assert response.status_code == 404


async def test_get_question_with_lang_includes_translation(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    question = await _seed_one(db_session)
    translation = await _seed_translation(db_session, question)

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}?lang=ru", headers=_auth_headers())

    assert response.status_code == 200
    body = response.json()
    assert body["translation"] == {
        "lang": "ru",
        "text": translation.text,
        "options": translation.options,
    }


async def test_get_question_without_lang_translation_is_null(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    question = await _seed_one(db_session)
    await _seed_translation(db_session, question)

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}", headers=_auth_headers())

    assert response.json()["translation"] is None


async def test_get_question_with_de_lang_translation_is_null(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    question = await _seed_one(db_session)
    await _seed_translation(db_session, question)  # only "ru" exists, not "de"

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}?lang=de", headers=_auth_headers())

    assert response.json()["translation"] is None


async def test_get_question_with_unknown_lang_translation_is_null(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    question = await _seed_one(db_session)
    await _seed_translation(db_session, question)  # only "ru" exists

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}?lang=fr", headers=_auth_headers())

    assert response.json()["translation"] is None


# --- explanation payload (issue #8) -------------------------------------------


async def test_get_question_with_lang_includes_explanation(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    question = await _seed_one(db_session)
    explanation = await _seed_explanation(db_session, question, lang="ru")

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}?lang=ru", headers=_auth_headers())

    assert response.status_code == 200
    body = response.json()
    assert body["explanation"] == {
        "lang": "ru",
        "why": explanation.why,
        "hint": explanation.hint,
    }


async def test_get_question_with_de_lang_includes_german_explanation(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    # Unlike translations, explanations DO exist for "de".
    question = await _seed_one(db_session)
    explanation = await _seed_explanation(
        db_session, question, lang="de", why="Weil...", hint="Merk dir..."
    )

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}?lang=de", headers=_auth_headers())

    assert response.status_code == 200
    body = response.json()
    assert body["explanation"] == {
        "lang": "de",
        "why": explanation.why,
        "hint": explanation.hint,
    }


async def test_get_question_without_lang_explanation_is_null(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    question = await _seed_one(db_session)
    await _seed_explanation(db_session, question)

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}", headers=_auth_headers())

    assert response.json()["explanation"] is None


async def test_get_question_with_lang_no_explanation_row_is_null(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    question = await _seed_one(db_session)
    await _seed_explanation(db_session, question, lang="ru")  # only "ru" exists

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}?lang=fr", headers=_auth_headers())

    assert response.json()["explanation"] is None
