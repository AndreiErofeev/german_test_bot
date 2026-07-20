"""POST/DELETE /api/me/marks/{question_id} + GET /api/me/marks (issue #32):
the Mini App's manual mark/unmark/list endpoints. Exercises the full stack
(initData auth + backend.core.marks) through the ASGI TestClient - see
backend/api/routes/marks.py for the documented JSON contract.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.models import Question, QuestionMark, User
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data


@pytest.fixture
def fake_bot_token(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", FAKE_BOT_TOKEN)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _override_session(app, db_sessionmaker):
    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override


async def _seed_question(db_session, **overrides) -> Question:
    defaults = dict(
        catalog_number=1,
        scope="general",
        text_de="Frage?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    defaults.update(overrides)
    question = Question(**defaults)
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    return question


async def _seed_user(db_session, tg_user_id: int, **overrides) -> User:
    user = User(tg_user_id=tg_user_id, **overrides)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# --- auth ------------------------------------------------------------------


async def test_get_marks_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.get("/api/me/marks")

    assert response.status_code == 401


async def test_post_mark_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.post("/api/me/marks/1")

    assert response.status_code == 401


async def test_delete_mark_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.delete("/api/me/marks/1")

    assert response.status_code == 401


# --- POST (mark) -------------------------------------------------------------


async def test_post_mark_creates_a_mark(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    init_data = build_init_data(user_id=2001)

    response = await client.post(
        f"/api/me/marks/{question.id}", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    assert response.json() == {"marked": True}
    rows = (await db_session.execute(select(QuestionMark))).scalars().all()
    assert len(rows) == 1
    assert rows[0].question_id == question.id


async def test_post_mark_404_for_missing_question(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=2002)

    response = await client.post(
        "/api/me/marks/999999", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 404


async def test_post_mark_is_idempotent(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    init_data = build_init_data(user_id=2003)
    headers = {"Authorization": f"tma {init_data}"}

    r1 = await client.post(f"/api/me/marks/{question.id}", headers=headers)
    r2 = await client.post(f"/api/me/marks/{question.id}", headers=headers)

    assert r1.status_code == 200
    assert r2.status_code == 200
    rows = (await db_session.execute(select(QuestionMark))).scalars().all()
    assert len(rows) == 1


# --- DELETE (unmark) ----------------------------------------------------------


async def test_delete_mark_removes_it(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    init_data = build_init_data(user_id=2004)
    headers = {"Authorization": f"tma {init_data}"}
    await client.post(f"/api/me/marks/{question.id}", headers=headers)

    response = await client.delete(f"/api/me/marks/{question.id}", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"marked": False}
    rows = (await db_session.execute(select(QuestionMark))).scalars().all()
    assert rows == []


async def test_delete_mark_on_an_unmarked_question_is_not_an_error(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    init_data = build_init_data(user_id=2005)

    response = await client.delete(
        f"/api/me/marks/{question.id}", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    assert response.json() == {"marked": False}


# --- GET (list) ----------------------------------------------------------------


async def test_get_marks_lists_marked_questions(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    q1 = await _seed_question(db_session, catalog_number=1, text_de="Erste Frage?")
    q2 = await _seed_question(db_session, catalog_number=2, scope="BY", text_de="Zweite Frage?")
    init_data = build_init_data(user_id=2006)
    headers = {"Authorization": f"tma {init_data}"}
    await client.post(f"/api/me/marks/{q1.id}", headers=headers)
    await client.post(f"/api/me/marks/{q2.id}", headers=headers)

    response = await client.get("/api/me/marks", headers=headers)

    assert response.status_code == 200
    marks = response.json()["marks"]
    assert {m["question_id"] for m in marks} == {q1.id, q2.id}
    by_id = {m["question_id"]: m for m in marks}
    assert by_id[q1.id]["catalog_number"] == 1
    assert by_id[q1.id]["scope"] == "general"
    assert by_id[q1.id]["text_de"] == "Erste Frage?"
    assert by_id[q2.id]["scope"] == "BY"


async def test_get_marks_empty_when_nothing_marked(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=2007)

    response = await client.get("/api/me/marks", headers={"Authorization": f"tma {init_data}"})

    assert response.status_code == 200
    assert response.json() == {"marks": []}


async def test_get_marks_excludes_unmarked_questions(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    q1 = await _seed_question(db_session, catalog_number=1)
    q2 = await _seed_question(db_session, catalog_number=2)
    init_data = build_init_data(user_id=2008)
    headers = {"Authorization": f"tma {init_data}"}
    await client.post(f"/api/me/marks/{q1.id}", headers=headers)
    await client.post(f"/api/me/marks/{q2.id}", headers=headers)
    await client.delete(f"/api/me/marks/{q2.id}", headers=headers)

    response = await client.get("/api/me/marks", headers=headers)

    marks = response.json()["marks"]
    assert [m["question_id"] for m in marks] == [q1.id]


# --- cross-user isolation (acceptance criterion) --------------------------------


async def test_marks_are_isolated_between_users(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    init_data_a = build_init_data(user_id=3001)
    init_data_b = build_init_data(user_id=3002)
    headers_a = {"Authorization": f"tma {init_data_a}"}
    headers_b = {"Authorization": f"tma {init_data_b}"}

    mark_response = await client.post(f"/api/me/marks/{question.id}", headers=headers_a)
    assert mark_response.status_code == 200

    # User B's list must not include user A's mark.
    b_list = await client.get("/api/me/marks", headers=headers_b)
    assert b_list.json() == {"marks": []}

    # User B deleting the same question_id must not remove user A's mark.
    b_delete = await client.delete(f"/api/me/marks/{question.id}", headers=headers_b)
    assert b_delete.status_code == 200

    a_list = await client.get("/api/me/marks", headers=headers_a)
    assert [m["question_id"] for m in a_list.json()["marks"]] == [question.id]
