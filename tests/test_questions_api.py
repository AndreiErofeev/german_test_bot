"""GET /api/questions/{id} debug endpoint (issue #3 acceptance criterion)."""

from backend.core.db import get_session
from backend.core.models import Question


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


async def test_get_question_returns_row_with_image(app, client, db_session, db_sessionmaker):
    question = await _seed_one(db_session)

    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get(f"/api/questions/{question.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == question.id
    assert body["scope"] == "general"
    assert len(body["options"]) == 4
    assert body["correct_index"] == 0
    assert body["image"] == "images/general_021.png"  # image reference is exposed


async def test_get_missing_question_returns_404(app, client, db_session, db_sessionmaker):
    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    response = await client.get("/api/questions/999999")

    assert response.status_code == 404
