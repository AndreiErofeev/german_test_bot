"""GET /api/me/dashboard (issue #10): the authed Mini App dashboard route.
Exercises the full stack (initData auth dependency + backend.core.dashboard
aggregation) through the ASGI TestClient. See backend/api/routes/dashboard.py
for the documented JSON contract.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.models import Attempt, Question, QuestionMark, User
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


async def test_dashboard_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.get("/api/me/dashboard")

    assert response.status_code == 401


async def test_dashboard_rejects_tampered_init_data(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=999, tamper_hash=True)

    response = await client.get(
        "/api/me/dashboard", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 401


async def test_dashboard_returns_contract_for_authed_user(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)

    db_session.add(
        Question(
            catalog_number=1,
            scope="general",
            text_de="Frage 1?",
            options=["A", "B", "C", "D"],
            correct_index=0,
            topic=None,
            catalog_version="test",
        )
    )
    await db_session.commit()

    init_data = build_init_data(user_id=777888999)
    response = await client.get(
        "/api/me/dashboard", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "ui_lang": None,
        "readiness": pytest.approx(body["readiness"]),
        "streak_days": 0,
        "due_count": 0,
        "pool_size": 1,
        "mastery": [{"topic": None, "mastery": 0.0, "attempted": 0, "total": 1}],
        "weakest_questions": [],
        "has_attempts": False,
        "explored_count": 0,
        "bundesland": None,
        "marked_count": 0,
        "bg_color": None,
    }
    assert 0.0 <= body["readiness"] <= 1.0


async def test_dashboard_reflects_ui_lang(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user = User(tg_user_id=333222111, ui_lang="ru")
    db_session.add(user)
    await db_session.commit()

    init_data = build_init_data(user_id=333222111)
    response = await client.get(
        "/api/me/dashboard", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ui_lang"] == "ru"
    assert body["pool_size"] == 0  # no questions seeded in this test


async def test_dashboard_creates_user_on_first_contact(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=444555666)

    response = await client.get(
        "/api/me/dashboard", headers={"Authorization": f"tma {init_data}"}
    )
    assert response.status_code == 200

    result = await db_session.execute(select(User).where(User.tg_user_id == 444555666))
    assert result.scalar_one_or_none() is not None


async def test_dashboard_has_attempts_true_and_bundesland_set(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)

    question = Question(
        catalog_number=1,
        scope="general",
        text_de="Frage 1?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        topic=None,
        catalog_version="test",
    )
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)

    user = User(tg_user_id=111222333, bundesland="BY")
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            mode="practice",
            chosen_option=0,
            is_correct=True,
        )
    )
    await db_session.commit()

    init_data = build_init_data(user_id=111222333)
    response = await client.get(
        "/api/me/dashboard", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["has_attempts"] is True
    assert body["bundesland"] == "BY"


async def test_dashboard_marked_count_reflects_the_users_marks(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)

    q1 = Question(
        catalog_number=1,
        scope="general",
        text_de="Frage 1?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    q2 = Question(
        catalog_number=2,
        scope="general",
        text_de="Frage 2?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    db_session.add_all([q1, q2])
    await db_session.commit()
    await db_session.refresh(q1)
    await db_session.refresh(q2)

    user = User(tg_user_id=555666777)
    other_user = User(tg_user_id=555666778)
    db_session.add_all([user, other_user])
    await db_session.commit()
    await db_session.refresh(user)
    await db_session.refresh(other_user)

    db_session.add_all(
        [
            QuestionMark(user_id=user.id, question_id=q1.id),
            QuestionMark(user_id=user.id, question_id=q2.id),
            QuestionMark(user_id=other_user.id, question_id=q1.id),
        ]
    )
    await db_session.commit()

    init_data = build_init_data(user_id=555666777)
    response = await client.get(
        "/api/me/dashboard", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    assert response.json()["marked_count"] == 2


async def test_dashboard_marked_count_leaves_out_saved_questions_outside_the_users_pool(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    own = Question(
        catalog_number=1,
        scope="BY",
        text_de="Frage 1?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    foreign = Question(
        catalog_number=1,
        scope="BE",
        text_de="Frage 2?",
        options=["A", "B", "C", "D"],
        correct_index=0,
        catalog_version="test",
    )
    user = User(tg_user_id=555666779, bundesland="BY")
    db_session.add_all([own, foreign, user])
    await db_session.commit()
    db_session.add_all(
        [
            QuestionMark(user_id=user.id, question_id=own.id),
            QuestionMark(user_id=user.id, question_id=foreign.id),
        ]
    )
    await db_session.commit()

    response = await client.get(
        "/api/me/dashboard",
        headers={"Authorization": f"tma {build_init_data(user_id=555666779)}"},
    )

    assert response.json()["marked_count"] == 1


async def test_dashboard_lists_weakest_questions_with_truncated_text(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)

    long_text = "Was bedeutet der Grundsatz der Gewaltenteilung im Grundgesetz " + "x" * 40 + "?"
    question = Question(
        catalog_number=7,
        scope="general",
        text_de=long_text,
        options=["A", "B", "C", "D"],
        correct_index=0,
        topic=None,
        catalog_version="test",
    )
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)

    user = User(tg_user_id=222333444)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    db_session.add_all(
        [
            Attempt(
                user_id=user.id,
                question_id=question.id,
                mode="practice",
                chosen_option=1,
                is_correct=False,
            ),
            Attempt(
                user_id=user.id,
                question_id=question.id,
                mode="practice",
                chosen_option=1,
                is_correct=False,
            ),
        ]
    )
    await db_session.commit()

    init_data = build_init_data(user_id=222333444)
    response = await client.get(
        "/api/me/dashboard", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    weakest = response.json()["weakest_questions"]
    assert len(weakest) == 1
    assert weakest[0]["catalog_number"] == 7
    assert weakest[0]["scope"] == "general"
    assert len(weakest[0]["text_de"]) <= 80


async def test_dashboard_reports_the_users_bg_color(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    db_session.add(User(tg_user_id=777, bg_color="lavender"))
    await db_session.commit()

    init_data = build_init_data(user_id=777)
    response = await client.get("/api/me/dashboard", headers={"Authorization": f"tma {init_data}"})

    assert response.json()["bg_color"] == "lavender"
