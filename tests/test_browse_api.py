"""GET /api/questions/browse?index=N (issue #33): the browsable full-catalog
read. Exercises the full stack (initData auth + backend.core.browse +
question_payload reuse) through the ASGI TestClient - see
backend/api/routes/browse.py for the documented JSON contract.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.models import (
    Attempt,
    Question,
    QuestionMark,
    QuestionTranslation,
    SrsState,
    User,
)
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
        text_de="Wie heißt die deutsche Verfassung?",
        options=["Grundgesetz", "Verfassung", "Satzung", "Charta"],
        correct_index=0,
        topic=None,
        image_path=None,
        image_credit=None,
        catalog_version="test",
    )
    defaults.update(overrides)
    question = Question(**defaults)
    db_session.add(question)
    await db_session.commit()
    await db_session.refresh(question)
    return question


async def _seed_questions(db_session, scope: str, count: int, start: int = 1) -> list[Question]:
    questions = []
    for i in range(start, start + count):
        q = Question(
            catalog_number=i,
            scope=scope,
            text_de=f"Frage {scope} {i}?",
            options=["A", "B", "C", "D"],
            correct_index=0,
            topic=None,
            image_path=None,
            image_credit=None,
            catalog_version="test",
        )
        db_session.add(q)
        questions.append(q)
    await db_session.commit()
    return questions


async def _seed_user(db_session, tg_user_id: int, **overrides) -> User:
    defaults = dict(bundesland="BY", show_translations=True, translation_lang="none")
    defaults.update(overrides)
    user = User(tg_user_id=tg_user_id, **defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


AUTH_TG_ID = 555000333


# --- auth --------------------------------------------------------------------


async def test_browse_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)

    response = await client.get("/api/questions/browse?index=1")

    assert response.status_code == 401


# --- contract / ordering ------------------------------------------------------


async def test_browse_returns_question_at_position_with_pool_total(
    app, client, db_session, db_sessionmaker, fake_bot_token, monkeypatch
):
    _override_session(app, db_sessionmaker)
    g1 = await _seed_question(db_session, catalog_number=1, scope="general")
    await _seed_question(db_session, catalog_number=2, scope="general", text_de="Zweite Frage?")
    await _seed_question(db_session, catalog_number=1, scope="BY", text_de="BY Frage?")
    await _seed_user(db_session, AUTH_TG_ID, bundesland="BY")
    monkeypatch.setattr(
        "backend.api.routes.browse.generate_perm", lambda options, rng=None: "3210"
    )

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["question_id"] == g1.id
    assert body["catalog_number"] == 1
    assert body["scope"] == "general"
    assert body["index"] == 1
    assert body["total"] == 3
    # perm "3210" -> catalog indices reversed, same contract as practice/next
    assert [o["index"] for o in body["options"]] == [3, 2, 1, 0]


async def test_browse_orders_general_first_then_bundesland_by_catalog_number(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    # Insert out of catalog order to prove ordering isn't insertion order.
    g3 = await _seed_question(db_session, catalog_number=3, scope="general", text_de="G3")
    g1 = await _seed_question(db_session, catalog_number=1, scope="general", text_de="G1")
    g2 = await _seed_question(db_session, catalog_number=2, scope="general", text_de="G2")
    by2 = await _seed_question(db_session, catalog_number=2, scope="BY", text_de="BY2")
    by1 = await _seed_question(db_session, catalog_number=1, scope="BY", text_de="BY1")
    await _seed_user(db_session, AUTH_TG_ID, bundesland="BY")
    init_data = build_init_data(user_id=AUTH_TG_ID)
    headers = {"Authorization": f"tma {init_data}"}

    ordered_ids = []
    for i in range(1, 6):
        response = await client.get(f"/api/questions/browse?index={i}", headers=headers)
        assert response.status_code == 200
        ordered_ids.append(response.json()["question_id"])

    assert ordered_ids == [g1.id, g2.id, g3.id, by1.id, by2.id]


async def test_browse_two_identical_calls_agree(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    for n in range(1, 6):
        await _seed_question(db_session, catalog_number=n, text_de=f"Frage {n}?")
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    init_data = build_init_data(user_id=AUTH_TG_ID)
    headers = {"Authorization": f"tma {init_data}"}

    r1 = await client.get("/api/questions/browse?index=3", headers=headers)
    r2 = await client.get("/api/questions/browse?index=3", headers=headers)

    assert r1.json()["question_id"] == r2.json()["question_id"]


async def test_browse_keeps_the_option_order_on_revisit(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    # QA 2026-10-02 #17: Next then Previous must not reshuffle the options.
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    orders = set()
    for _ in range(5):
        response = await client.get("/api/questions/browse?index=1", headers=headers)
        orders.add(tuple(o["index"] for o in response.json()["options"]))

    assert len(orders) == 1


# --- pool scoping --------------------------------------------------------------


async def test_browse_user_with_by_never_sees_a_be_scoped_question(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session, catalog_number=1, scope="general")
    await _seed_question(db_session, catalog_number=1, scope="BY", text_de="BY frage")
    await _seed_question(db_session, catalog_number=1, scope="BE", text_de="BE frage")
    await _seed_user(db_session, AUTH_TG_ID, bundesland="BY")
    init_data = build_init_data(user_id=AUTH_TG_ID)
    headers = {"Authorization": f"tma {init_data}"}

    total = (
        await client.get("/api/questions/browse?index=1", headers=headers)
    ).json()["total"]
    assert total == 2  # general + BY only, never BE

    scopes_seen = set()
    for i in range(1, total + 1):
        response = await client.get(f"/api/questions/browse?index={i}", headers=headers)
        scopes_seen.add(response.json()["scope"])
    assert scopes_seen == {"general", "BY"}


async def test_browse_total_is_310_for_a_full_catalog_onboarded_user(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_questions(db_session, "general", 300)
    await _seed_questions(db_session, "BY", 10)
    await _seed_user(db_session, AUTH_TG_ID, bundesland="BY")
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 310


async def test_browse_no_bundesland_defensive_case_total_is_300(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_questions(db_session, "general", 300)
    await _seed_questions(db_session, "BY", 10)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 200
    assert response.json()["total"] == 300


# --- 404 / 422 -----------------------------------------------------------------


async def test_browse_out_of_range_index_is_404_not_a_clamp(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    init_data = build_init_data(user_id=AUTH_TG_ID)
    headers = {"Authorization": f"tma {init_data}"}

    too_high = await client.get("/api/questions/browse?index=2", headers=headers)
    zero = await client.get("/api/questions/browse?index=0", headers=headers)
    negative = await client.get("/api/questions/browse?index=-1", headers=headers)

    assert too_high.status_code == 404
    assert zero.status_code == 404
    assert negative.status_code == 404


async def test_browse_non_integer_index_is_422(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=abc", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 422


async def test_browse_missing_index_is_422(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 422


async def test_browse_empty_pool_is_404(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)  # no questions seeded
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.status_code == 404


# --- prior answer state restoration --------------------------------------------


async def test_browse_untouched_question_has_no_chosen_or_correct_index(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    body = response.json()
    assert body["chosen_index"] is None
    assert body["correct_index"] is None


async def test_browse_restores_a_wrong_prior_answer(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)  # correct_index=0
    user = await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            mode="practice",
            chosen_option=1,
            is_correct=False,
        )
    )
    await db_session.commit()
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    body = response.json()
    assert body["chosen_index"] == 1
    assert body["correct_index"] == 0


async def test_browse_restores_a_correct_prior_answer(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)  # correct_index=0
    user = await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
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
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    body = response.json()
    assert body["chosen_index"] == 0
    assert body["correct_index"] == 0


async def test_browse_restores_the_most_recent_of_several_attempts(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)  # correct_index=0
    user = await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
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
                chosen_option=0,
                is_correct=True,
            ),
        ]
    )
    await db_session.commit()
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.json()["chosen_index"] == 0


async def test_browse_prior_answer_is_scoped_per_user(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    other_user = await _seed_user(db_session, AUTH_TG_ID + 1, bundesland=None)
    db_session.add(
        Attempt(
            user_id=other_user.id,
            question_id=question.id,
            mode="practice",
            chosen_option=1,
            is_correct=False,
        )
    )
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    await db_session.commit()
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    body = response.json()
    assert body["chosen_index"] is None
    assert body["correct_index"] is None


# --- marked (issue #32) ---------------------------------------------------------


async def test_browse_marked_reflects_the_users_mark(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    db_session.add(QuestionMark(user_id=user.id, question_id=question.id))
    await db_session.commit()
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.json()["marked"] is True


async def test_browse_marked_is_false_when_unmarked(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.json()["marked"] is False


# --- translation reuse (issue #31 / question_payload) ---------------------------


async def test_browse_includes_translation_when_enabled(
    app, client, db_session, db_sessionmaker, fake_bot_token, monkeypatch
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    db_session.add(
        QuestionTranslation(
            question_id=question.id,
            lang="ru",
            text="Как называется немецкая конституция?",
            options=["Основной закон", "Конституция", "Устав", "Хартия"],
        )
    )
    await db_session.commit()
    await _seed_user(
        db_session, AUTH_TG_ID, bundesland=None, show_translations=True, translation_lang="ru"
    )
    monkeypatch.setattr(
        "backend.api.routes.browse.generate_perm", lambda options, rng=None: "1032"
    )

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    body = response.json()
    assert body["translation"] == {
        "text": "Как называется немецкая конституция?",
        "options": [
            {"index": 1, "text": "Конституция"},
            {"index": 0, "text": "Основной закон"},
            {"index": 3, "text": "Хартия"},
            {"index": 2, "text": "Устав"},
        ],
    }


async def test_browse_excludes_translation_when_toggled_off(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    db_session.add(
        QuestionTranslation(
            question_id=question.id, lang="ru", text="...", options=["a", "b", "c", "d"]
        )
    )
    await db_session.commit()
    await _seed_user(
        db_session, AUTH_TG_ID, bundesland=None, show_translations=False, translation_lang="ru"
    )
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get(
        "/api/questions/browse?index=1", headers={"Authorization": f"tma {init_data}"}
    )

    assert response.json()["translation"] is None


# --- shared write path (owner decision) -----------------------------------------


async def test_answering_a_browsed_question_reuses_practice_answer_and_is_visible_to_browse(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    """Owner decision (issue #33): answering while browsing reuses
    POST /api/practice/answer unchanged - no parallel write path. This test
    proves the round-trip: answer via the practice endpoint, then GET the
    same browse position again and see the Attempt reflected, exactly as a
    real client would (fetch -> answer -> revisit).
    """
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)  # correct_index=0
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    init_data = build_init_data(user_id=AUTH_TG_ID)
    headers = {"Authorization": f"tma {init_data}"}

    answer_response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 1},
        headers=headers,
    )
    assert answer_response.status_code == 200

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].mode == "practice"

    browse_response = await client.get("/api/questions/browse?index=1", headers=headers)
    body = browse_response.json()
    assert body["chosen_index"] == 1
    assert body["correct_index"] == 0


@pytest.mark.parametrize(
    ("reps", "expected"),
    [(None, ("not_seen", 0, False)), (0, ("in_progress", 0, True)), (4, ("learned", 3, False))],
)
async def test_browse_carries_the_circles_of_the_question(
    app, client, db_session, db_sessionmaker, fake_bot_token, reps, expected
):
    from datetime import UTC, datetime

    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session, catalog_number=1, scope="general")
    user = await _seed_user(db_session, AUTH_TG_ID, bundesland="BY")
    if reps is not None:
        db_session.add(
            SrsState(
                user_id=user.id, question_id=question.id, reps=reps,
                due_at=datetime.now(tz=UTC),
            )
        )
        await db_session.commit()
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    body = (await client.get("/api/questions/browse?index=1", headers=headers)).json()

    assert (body["status"], body["streak"], body["last_wrong"]) == expected


async def test_browse_ignores_an_exam_answer_so_the_question_can_still_be_practised(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)  # correct_index=0
    user = await _seed_user(db_session, AUTH_TG_ID, bundesland=None)
    db_session.add(
        Attempt(
            user_id=user.id, question_id=question.id, mode="exam", chosen_option=1, is_correct=False
        )
    )
    await db_session.commit()
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    body = (await client.get("/api/questions/browse?index=1", headers=headers)).json()

    assert (body["chosen_index"], body["correct_index"]) == (None, None)
    answer = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 0},
        headers=headers,
    )
    assert answer.status_code == 200
    body = (await client.get("/api/questions/browse?index=1", headers=headers)).json()
    assert (body["chosen_index"], body["correct_index"]) == (0, 0)
