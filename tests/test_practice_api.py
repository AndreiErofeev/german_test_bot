"""GET /api/practice/next + POST /api/practice/answer (issue #11, part A):
Mini App practice loop over REST. Exercises the full stack (initData auth +
backend.core.practice_selection/srs/randomization/explanations) through the
ASGI TestClient, mirroring backend.bot.handlers.practice's semantics.
"""

from __future__ import annotations

import pytest
from fastapi import Depends, Header
from sqlalchemy import select, update

from backend.api.auth import get_current_user
from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.explanations import REAL_EXPLANATION_LANGS  # noqa: F401  (documents lang set)
from backend.core.models import (
    Attempt,
    Explanation,
    Question,
    QuestionMark,
    QuestionTranslation,
    SrsState,
    User,
)
from backend.core.practice_selection import pick_next_question
from backend.core.question_status import LEARNED_STREAK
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


async def _seed_user(db_session, tg_user_id: int, **overrides) -> User:
    defaults = dict(bundesland="BY", show_translations=True, translation_lang="none")
    defaults.update(overrides)
    user = User(tg_user_id=tg_user_id, **defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


AUTH_TG_ID = 555000111


# --- GET /api/practice/next ----------------------------------------------------


async def test_practice_next_requires_auth(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)

    response = await client.get("/api/practice/next")

    assert response.status_code == 401


async def test_practice_next_returns_shuffled_question_with_catalog_indices(
    app, client, db_session, db_sessionmaker, fake_bot_token, monkeypatch
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID)
    monkeypatch.setattr("backend.api.routes.practice.generate_perm", lambda options: "3210")

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

    assert response.status_code == 200
    body = response.json()
    assert body["no_more"] is False
    assert body["question_id"] == question.id
    assert body["catalog_number"] == 1
    assert body["scope"] == "general"
    assert body["text_de"] == question.text_de
    # perm "3210": display position 0 -> catalog index 3, etc.
    assert body["options"] == [
        {"index": 3, "text": "Charta"},
        {"index": 2, "text": "Satzung"},
        {"index": 1, "text": "Verfassung"},
        {"index": 0, "text": "Grundgesetz"},
    ]
    assert body["translation"] is None
    assert body["image_url"] is None


async def test_practice_next_never_shuffles_placeholder_options(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(
        db_session,
        text_de="Welche Zahl zeigt den Bundesadler?",
        options=["1", "2", "3", "4"],
        correct_index=2,
        image_path="images/general_021.png",
    )
    await _seed_user(db_session, AUTH_TG_ID)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    # Real (unseeded) randomness across many requests - the placeholder rule
    # must hold every time, not just for a lucky seed.
    for _ in range(10):
        response = await client.get(
            "/api/practice/next", headers={"Authorization": f"tma {init_data}"}
        )
        assert response.status_code == 200
        options = response.json()["options"]
        assert [o["index"] for o in options] == [0, 1, 2, 3]


async def test_practice_next_image_url_points_at_static_images_route(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(
        db_session,
        options=["1", "2", "3", "4"],
        correct_index=0,
        image_path="images/general_021.png",
    )
    await _seed_user(db_session, AUTH_TG_ID)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

    assert response.json()["image_url"] == "/images/general_021.png"


async def test_practice_next_includes_translation_when_enabled(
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
    await _seed_user(db_session, AUTH_TG_ID, show_translations=True, translation_lang="ru")
    monkeypatch.setattr("backend.api.routes.practice.generate_perm", lambda options: "1032")

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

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
    # German options carry the same permutation
    assert [o["index"] for o in body["options"]] == [1, 0, 3, 2]


async def test_practice_next_omits_translated_options_for_placeholder_options(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    # Placeholder image questions' translations carry "1".."4" too (all 108
    # en/ru/tr rows in content/translations.json). Sending them made the
    # Mini App's OptionList print "1 / 1", "2 / 2"... under each button; the
    # bot already drops the translated option list for these. The translated
    # stem still comes through.
    _override_session(app, db_sessionmaker)
    question = await _seed_question(
        db_session,
        text_de="Welche Zahl zeigt den Bundesadler?",
        options=["1", "2", "3", "4"],
        correct_index=2,
        image_path="images/general_021.png",
    )
    db_session.add(
        QuestionTranslation(
            question_id=question.id,
            lang="ru",
            text="Какое число показывает федерального орла?",
            options=["1", "2", "3", "4"],
        )
    )
    await db_session.commit()
    await _seed_user(db_session, AUTH_TG_ID, show_translations=True, translation_lang="ru")

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

    body = response.json()
    assert body["translation"] == {
        "text": "Какое число показывает федерального орла?",
        "options": [],
    }
    assert [o["text"] for o in body["options"]] == ["1", "2", "3", "4"]


async def test_practice_next_excludes_translation_when_user_declined_one(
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
    await _seed_user(db_session, AUTH_TG_ID, show_translations=True, translation_lang="none")

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

    assert response.json()["translation"] is None


async def test_practice_next_keeps_translation_and_reports_flag_when_toggled_off(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    # The Mini App's practice toggle flips show_translations mid-card, so the
    # payload keeps the translation and the client gates on the flag.
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    db_session.add(
        QuestionTranslation(
            question_id=question.id, lang="ru", text="...", options=["a", "b", "c", "d"]
        )
    )
    await db_session.commit()
    await _seed_user(db_session, AUTH_TG_ID, show_translations=False, translation_lang="ru")

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

    body = response.json()
    assert body["translation"]["text"] == "..."
    assert body["show_translations"] is False
    assert body["translation_lang"] == "ru"


async def test_practice_next_reports_no_translation_lang_when_declined(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID, show_translations=True, translation_lang="none")

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

    assert response.json()["translation_lang"] == "none"


async def test_practice_next_marked_is_false_for_an_unmarked_question(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID)

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

    assert response.json()["marked"] is False


async def test_practice_next_marked_is_true_for_a_marked_question(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    db_session.add(QuestionMark(user_id=user.id, question_id=question.id))
    await db_session.commit()

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

    assert response.json()["marked"] is True


async def test_practice_next_returns_no_more_when_pool_exhausted(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)  # empty pool, no questions seeded

    init_data = build_init_data(user_id=AUTH_TG_ID)
    response = await client.get("/api/practice/next", headers={"Authorization": f"tma {init_data}"})

    assert response.status_code == 200
    assert response.json() == {"no_more": True}


async def test_home_practice_keeps_serving_after_every_question_is_answered(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID)
    first = await _seed_question(db_session, catalog_number=1)
    second = await _seed_question(db_session, catalog_number=2)
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    served = []
    for _ in range(6):
        body = (await client.get("/api/practice/next", headers=headers)).json()
        assert body["no_more"] is False
        served.append(body["question_id"])
        await client.post(
            "/api/practice/answer",
            headers=headers,
            json={"question_id": body["question_id"], "chosen_index": 0},
        )

    assert set(served) == {first.id, second.id}
    assert all(a != b for a, b in zip(served, served[1:]))  # never the one just answered


async def test_practice_card_carries_the_circles_before_and_after_the_answer(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID)
    question = await _seed_question(db_session)
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    def circles(body):
        return body["status"], body["streak"], body["last_wrong"]

    card = (await client.get("/api/practice/next", headers=headers)).json()
    assert circles(card) == ("not_seen", 0, False)

    wrong = await client.post(
        "/api/practice/answer", headers=headers,
        json={"question_id": question.id, "chosen_index": 1},
    )
    assert circles(wrong.json()) == ("in_progress", 0, True)

    card = (await client.get("/api/practice/next", headers=headers)).json()
    assert circles(card) == ("in_progress", 0, True)

    right = await client.post(
        "/api/practice/answer", headers=headers,
        json={"question_id": question.id, "chosen_index": 0},
    )
    assert circles(right.json()) == ("in_progress", 1, False)


# --- POST /api/practice/answer -------------------------------------------------


async def test_practice_answer_requires_auth(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)

    response = await client.post("/api/practice/answer", json={"question_id": 1, "chosen_index": 0})

    assert response.status_code == 401


async def test_practice_answer_404_for_missing_question(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": 999999, "chosen_index": 0},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize("chosen_index", [-1, 4, 100])
async def test_practice_answer_422_for_out_of_range_chosen_index(
    app, client, db_session, db_sessionmaker, fake_bot_token, chosen_index
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": chosen_index},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


async def test_practice_answer_records_attempt_and_srs_state(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 0},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["is_correct"] is True
    assert body["correct_index"] == 0

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].user_id == user.id
    assert attempts[0].question_id == question.id
    assert attempts[0].mode == "practice"
    assert attempts[0].is_correct is True

    srs_rows = (await db_session.execute(select(SrsState))).scalars().all()
    assert len(srs_rows) == 1
    assert srs_rows[0].user_id == user.id
    assert srs_rows[0].question_id == question.id


async def test_practice_answer_makes_the_open_bot_question_stale(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    # QA 2026-10-02 #3: the same served question was answered in the Mini
    # App and then again on the open bot message.
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID, practice_message_id=777)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 0},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    await db_session.refresh(user)
    assert user.practice_message_id is None


async def test_practice_answer_keeps_a_bot_question_sent_during_the_request(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    # Review finding: the route cleared practice_message_id via the User row
    # read at request start, so a bot question sent meanwhile went stale.
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID, practice_message_id=777)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    async def _user_then_bot_sends(
        authorization: str | None = Header(default=None),
        session=Depends(get_session),
    ):
        current = await get_current_user(authorization, session)
        async with db_sessionmaker() as other:
            await other.execute(
                update(User).where(User.id == current.id).values(practice_message_id=888)
            )
            await other.commit()
        return current

    app.dependency_overrides[get_current_user] = _user_then_bot_sends

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 0},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    await db_session.refresh(user)
    assert user.practice_message_id == 888


async def test_practice_answer_wrong_choice_is_scored_incorrect(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)  # correct_index=0
    await _seed_user(db_session, AUTH_TG_ID)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 1},
        headers={"Authorization": f"tma {init_data}"},
    )

    body = response.json()
    assert body["is_correct"] is False
    assert body["correct_index"] == 0


async def test_practice_answer_includes_explanation_in_users_language(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    db_session.add(
        Explanation(
            question_id=question.id,
            lang="ru",
            why="Weil...",
            hint="Merk dir...",
        )
    )
    await db_session.commit()
    await _seed_user(db_session, AUTH_TG_ID, translation_lang="ru")
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 0},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.json()["explanation"] == {"why": "Weil...", "hint": "Merk dir..."}


async def test_practice_answer_explanation_is_null_when_missing(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 0},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.json()["explanation"] is None


async def test_practice_answer_duplicate_submits_record_separate_attempts(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID)
    init_data = build_init_data(user_id=AUTH_TG_ID)
    payload = {"question_id": question.id, "chosen_index": 0}
    headers = {"Authorization": f"tma {init_data}"}

    r1 = await client.post("/api/practice/answer", json=payload, headers=headers)
    r2 = await client.post("/api/practice/answer", json=payload, headers=headers)

    assert r1.status_code == 200
    assert r2.status_code == 200
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 2


async def test_practice_answer_records_a_4th_answer_to_a_question_capped_today(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    # Question detail is not blocked: the limit applies only when practice serves a question.
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    await _seed_user(db_session, AUTH_TG_ID)
    payload = {"question_id": question.id, "chosen_index": 0}
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    responses = [
        await client.post("/api/practice/answer", json=payload, headers=headers) for _ in range(4)
    ]

    assert [r.status_code for r in responses] == [200] * 4
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 4


# --- shared state acceptance criterion -----------------------------------------


async def test_practice_answer_srs_state_is_read_by_bots_pick_next_question(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    """Answering via POST /api/practice/answer must write the same
    srs_state/attempts rows the bot's practice loop reads (issue #11
    acceptance criterion: "Attempts/SRS state shared with bot"). Seeds a
    single-question pool, answers it wrong via the API (which puts the
    review immediately due, interval_days=0), then calls
    backend.core.practice_selection.pick_next_question directly - the same
    function backend.bot.handlers.practice.send_question calls - and
    confirms it now sees the question as reviewed (due), proving the write
    from the API path is visible to the bot's read path.
    """
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 1},  # wrong -> due immediately
        headers={"Authorization": f"tma {init_data}"},
    )
    assert response.status_code == 200

    next_question = await pick_next_question(db_session, user.id, user.bundesland)
    assert next_question is not None
    assert next_question.id == question.id


# --- auto-mark / auto-unmark (issue #32) ----------------------------------------


async def _marks_for(db_session, user_id: int) -> list[QuestionMark]:
    return (
        (await db_session.execute(select(QuestionMark).where(QuestionMark.user_id == user_id)))
        .scalars()
        .all()
    )


async def test_practice_answer_marks_wrong_answer_when_auto_mark_wrong_is_on(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)  # correct_index=0
    user = await _seed_user(db_session, AUTH_TG_ID, auto_mark_wrong=True)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 1},  # wrong
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["marked"] is True
    marks = await _marks_for(db_session, user.id)
    assert len(marks) == 1
    assert marks[0].question_id == question.id


async def test_practice_answer_does_not_mark_wrong_answer_when_auto_mark_wrong_is_off(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID, auto_mark_wrong=False)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 1},  # wrong
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    assert await _marks_for(db_session, user.id) == []


async def _seed_marked_streak(db_session, user, question, reps: int) -> None:
    """Mark the question and give it a streak last stepped two days ago, so a correct
    answer now adds one step."""
    from datetime import UTC, datetime, timedelta

    two_days_ago = datetime.now(tz=UTC) - timedelta(days=2)
    db_session.add(QuestionMark(user_id=user.id, question_id=question.id))
    db_session.add(
        SrsState(
            user_id=user.id,
            question_id=question.id,
            reps=reps,
            interval_days=1,
            due_at=two_days_ago,
            last_reviewed_at=two_days_ago,
        )
    )
    await db_session.commit()


async def test_practice_answer_unsaves_the_question_it_makes_learned_when_auto_unmark_learned_is_on(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)  # correct_index=0
    user = await _seed_user(db_session, AUTH_TG_ID, auto_unmark_learned=True)
    await _seed_marked_streak(db_session, user, question, reps=LEARNED_STREAK - 1)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 0},  # correct
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "learned"
    assert body["marked"] is False
    assert await _marks_for(db_session, user.id) == []


async def test_practice_answer_keeps_the_question_it_makes_learned_when_auto_unmark_learned_is_off(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID, auto_unmark_learned=False)
    await _seed_marked_streak(db_session, user, question, reps=LEARNED_STREAK - 1)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 0},  # correct
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    assert response.json()["marked"] is True
    marks = await _marks_for(db_session, user.id)
    assert [mark.question_id for mark in marks] == [question.id]


async def test_practice_answer_keeps_a_correctly_answered_question_that_is_not_learned_yet(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID, auto_unmark_learned=True)
    await _seed_marked_streak(db_session, user, question, reps=0)
    init_data = build_init_data(user_id=AUTH_TG_ID)

    response = await client.post(
        "/api/practice/answer",
        json={"question_id": question.id, "chosen_index": 0},  # correct: streak 1
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    assert response.json()["marked"] is True
    assert len(await _marks_for(db_session, user.id)) == 1


# --- due queue: GET /api/practice/due + GET /api/practice/next?source=due ---------


async def _seed_due_scenario(db_session):
    """One user, four questions: two due now (the older one first), one due
    tomorrow, one never seen. Returns (user, due_oldest, due_newer, future, unseen)."""
    from datetime import UTC, datetime, timedelta

    now = datetime.now(tz=UTC)
    user = await _seed_user(db_session, AUTH_TG_ID)
    due_newer = await _seed_question(db_session, catalog_number=1)
    due_oldest = await _seed_question(db_session, catalog_number=2)
    future = await _seed_question(db_session, catalog_number=3)
    unseen = await _seed_question(db_session, catalog_number=4)
    for question, delta in (
        (due_newer, timedelta(hours=-1)),
        (due_oldest, timedelta(days=-3)),
        (future, timedelta(days=1)),
    ):
        db_session.add(SrsState(user_id=user.id, question_id=question.id, due_at=now + delta))
    await db_session.commit()
    return user, due_oldest, due_newer, future, unseen


async def test_due_list_equals_the_questions_counted_in_due_count(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    _, due_oldest, due_newer, _, _ = await _seed_due_scenario(db_session)
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    due = await client.get("/api/practice/due", headers=headers)
    dashboard = await client.get("/api/me/dashboard", headers=headers)

    assert due.status_code == 200
    ids = [row["question_id"] for row in due.json()["questions"]]
    assert ids == [due_oldest.id, due_newer.id]  # most overdue first
    assert dashboard.json()["due_count"] == len(ids)


async def test_due_list_rows_carry_label_fields_and_mark(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user, due_oldest, _, _, _ = await _seed_due_scenario(db_session)
    db_session.add(QuestionMark(user_id=user.id, question_id=due_oldest.id))
    await db_session.commit()
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    rows = (await client.get("/api/practice/due", headers=headers)).json()["questions"]

    assert rows[0] == {
        "question_id": due_oldest.id,
        "scope": "general",
        "catalog_number": 2,
        "text_de": due_oldest.text_de,
        "marked": True,
        "index": 2,  # position in the pool, as in the Questions tab
        "status": "in_progress",  # an SRS row at streak 0
        "streak": 0,
        "last_wrong": True,
        "capped_today": False,
    }
    assert rows[1]["marked"] is False


async def test_due_list_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    assert (await client.get("/api/practice/due")).status_code == 401


async def test_practice_next_source_due_serves_only_due_questions_then_no_more(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    _, due_oldest, due_newer, _, _ = await _seed_due_scenario(db_session)
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    served = []
    for _ in range(2):
        body = (await client.get("/api/practice/next?source=due", headers=headers)).json()
        assert body["no_more"] is False
        served.append(body["question_id"])
        answer = await client.post(
            "/api/practice/answer",
            headers=headers,
            json={"question_id": body["question_id"], "chosen_index": 0},
        )
        assert answer.json()["is_correct"] is True  # correct answer pushes due_at out

    assert sorted(served) == sorted([due_oldest.id, due_newer.id])
    # An unseen question and a future one exist, but neither is due.
    done = await client.get("/api/practice/next?source=due", headers=headers)
    assert done.json() == {"no_more": True}


async def test_due_practice_ends_with_no_more_when_every_due_question_has_3_answers_today(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    _, due_oldest, due_newer, _, _ = await _seed_due_scenario(db_session)
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    for _ in range(3):
        for question in (due_oldest, due_newer):
            wrong = await client.post(
                "/api/practice/answer",
                headers=headers,
                json={"question_id": question.id, "chosen_index": 1},
            )
            assert wrong.json()["is_correct"] is False  # stays due
    listed = (await client.get("/api/practice/due", headers=headers)).json()["questions"]
    dashboard = (await client.get("/api/me/dashboard", headers=headers)).json()
    done = await client.get("/api/practice/next?source=due", headers=headers)

    assert done.json() == {"no_more": True, "capped_today": True}
    # The due list keeps them; the Home due count leaves them out.
    assert sorted(row["question_id"] for row in listed) == sorted([due_oldest.id, due_newer.id])
    assert dashboard["due_count"] == 0


async def test_due_list_marks_questions_capped_today_and_lists_them_last(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user, due_oldest, due_newer, _, _ = await _seed_due_scenario(db_session)
    for _ in range(3):
        db_session.add(
            Attempt(
                user_id=user.id,
                question_id=due_oldest.id,
                mode="practice",
                chosen_option=1,
                is_correct=False,
            )
        )
    await db_session.commit()
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    rows = (await client.get("/api/practice/due", headers=headers)).json()["questions"]

    assert [(row["question_id"], row["capped_today"]) for row in rows] == [
        (due_newer.id, False),
        (due_oldest.id, True),
    ]


async def test_due_practice_reads_the_clock_once_per_request(
    app, client, db_session, db_sessionmaker, fake_bot_token, monkeypatch
):
    # The route's clock says a question is due; every check in the request must agree.
    from datetime import UTC, datetime, timedelta

    import backend.api.routes.practice as practice_route

    later = datetime.now(tz=UTC) + timedelta(hours=2)

    class _LaterClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return later

    monkeypatch.setattr(practice_route, "datetime", _LaterClock)
    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question = await _seed_question(db_session)
    db_session.add(
        SrsState(user_id=user.id, question_id=question.id, due_at=later - timedelta(hours=1))
    )
    await db_session.commit()
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    body = (await client.get("/api/practice/next?source=due", headers=headers)).json()

    assert body["no_more"] is False
    assert body["question_id"] == question.id


async def test_practice_next_rejects_an_unknown_source(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID)
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    response = await client.get("/api/practice/next?source=bogus", headers=headers)

    assert response.status_code == 422


async def test_due_set_excludes_a_question_of_another_bundesland(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    from datetime import UTC, datetime, timedelta

    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID, bundesland="BY")
    own = await _seed_question(db_session, catalog_number=1)
    foreign = await _seed_question(db_session, catalog_number=1, scope="BE")
    past = datetime.now(tz=UTC) - timedelta(days=1)
    for question in (own, foreign):
        db_session.add(SrsState(user_id=user.id, question_id=question.id, due_at=past))
    await db_session.commit()
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    listed = (await client.get("/api/practice/due", headers=headers)).json()["questions"]
    dashboard = (await client.get("/api/me/dashboard", headers=headers)).json()
    served = (await client.get("/api/practice/next?source=due", headers=headers)).json()

    assert [row["question_id"] for row in listed] == [own.id]
    assert dashboard["due_count"] == 1
    assert served["question_id"] == own.id


async def test_due_practice_serves_most_overdue_first_and_a_wrong_answer_goes_last(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    _, due_oldest, due_newer, _, _ = await _seed_due_scenario(db_session)
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    first = (await client.get("/api/practice/next?source=due", headers=headers)).json()
    assert first["question_id"] == due_oldest.id
    wrong = await client.post(
        "/api/practice/answer",
        headers=headers,
        json={"question_id": due_oldest.id, "chosen_index": 1},
    )
    assert wrong.json()["is_correct"] is False
    second = (await client.get("/api/practice/next?source=due", headers=headers)).json()
    assert second["question_id"] == due_newer.id
    await client.post(
        "/api/practice/answer",
        headers=headers,
        json={"question_id": due_newer.id, "chosen_index": 0},
    )

    # The wrongly answered question is still due and is served after the others.
    third = (await client.get("/api/practice/next?source=due", headers=headers)).json()
    listed = (await client.get("/api/practice/due", headers=headers)).json()["questions"]
    assert third["question_id"] == due_oldest.id
    assert [row["question_id"] for row in listed] == [due_oldest.id]


async def test_due_questions_with_equal_due_time_come_in_question_id_order(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    from datetime import UTC, datetime, timedelta

    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    questions = [await _seed_question(db_session, catalog_number=n) for n in (1, 2, 3)]
    past = datetime.now(tz=UTC) - timedelta(days=1)
    rows = [
        SrsState(user_id=user.id, question_id=question.id, due_at=past) for question in questions
    ]
    db_session.add_all(rows)
    await db_session.commit()
    # Rewrite the lowest-id question and its SRS row last, so they are stored after the
    # others and an unordered query would return that question last.
    await db_session.execute(
        update(SrsState).where(SrsState.id == rows[0].id).values(due_at=past)
    )
    await db_session.execute(
        update(Question).where(Question.id == questions[0].id).values(text_de="Geändert?")
    )
    await db_session.commit()
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    listed = (await client.get("/api/practice/due", headers=headers)).json()["questions"]
    served = (await client.get("/api/practice/next?source=due", headers=headers)).json()

    assert [row["question_id"] for row in listed] == [q.id for q in questions]
    assert served["question_id"] == questions[0].id


async def test_due_rows_carry_the_status_of_the_questions_list(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    from datetime import UTC, datetime, timedelta

    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    learned = await _seed_question(db_session, catalog_number=1)
    in_progress = await _seed_question(db_session, catalog_number=2)
    past = datetime.now(tz=UTC) - timedelta(days=1)
    db_session.add_all(
        [
            SrsState(user_id=user.id, question_id=learned.id, due_at=past, reps=3),
            SrsState(user_id=user.id, question_id=in_progress.id, due_at=past, reps=0),
            Attempt(
                user_id=user.id, question_id=learned.id, mode="practice",
                chosen_option=0, is_correct=True,
            ),
            Attempt(
                user_id=user.id, question_id=in_progress.id, mode="practice",
                chosen_option=1, is_correct=False,
            ),
        ]
    )
    await db_session.commit()
    headers = {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}

    due = (await client.get("/api/practice/due", headers=headers)).json()["questions"]
    listed = (await client.get("/api/questions/list", headers=headers)).json()["rows"]

    assert {row["question_id"]: row["status"] for row in due} == {
        learned.id: "learned",
        in_progress.id: "in_progress",
    }
    by_id = {row["question_id"]: row for row in listed}
    assert all(by_id[row["question_id"]]["status"] == row["status"] for row in due)
    assert all(by_id[row["question_id"]]["index"] == row["index"] for row in due)

# --- saved round: GET /api/practice/next?source=saved ------------------------------


def _saved_headers() -> dict[str, str]:
    return {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}


async def _save(db_session, user, *questions) -> None:
    for question in questions:
        db_session.add(QuestionMark(user_id=user.id, question_id=question.id))
    await db_session.commit()


async def _practice_attempt(db_session, user, question, *, is_correct: bool, at=None) -> None:
    from datetime import UTC, datetime

    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            mode="practice",
            chosen_option=0 if is_correct else 1,
            is_correct=is_correct,
            answered_at=at or datetime.now(tz=UTC),
        )
    )
    await db_session.commit()


async def test_saved_practice_serves_only_saved_questions_then_no_more(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    saved = await _seed_question(db_session, catalog_number=1)
    await _seed_question(db_session, catalog_number=2)  # not saved
    await _save(db_session, user, saved)

    first = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()
    await client.post(
        "/api/practice/answer",
        headers=_saved_headers(),
        json={"question_id": saved.id, "chosen_index": 0},  # correct: out of today's round
    )
    done = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()

    assert first["question_id"] == saved.id
    assert first["no_more"] is False
    assert first["marked"] is True
    assert done == {"no_more": True}


async def test_saved_practice_ignores_marks_of_other_users(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID)
    other = await _seed_user(db_session, AUTH_TG_ID + 1)
    question = await _seed_question(db_session)
    await _save(db_session, other, question)

    body = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()

    assert body == {"no_more": True}


async def test_saved_practice_skips_a_question_answered_correctly_today_but_not_a_wrong_one(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    correct_today = await _seed_question(db_session, catalog_number=1)
    wrong_today = await _seed_question(db_session, catalog_number=2)
    await _save(db_session, user, correct_today, wrong_today)
    await _practice_attempt(db_session, user, correct_today, is_correct=True)
    await _practice_attempt(db_session, user, wrong_today, is_correct=False)

    body = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()

    assert body["question_id"] == wrong_today.id


async def test_saved_practice_ignores_exam_answers(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    from datetime import UTC, datetime

    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question = await _seed_question(db_session)
    await _save(db_session, user, question)
    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            mode="exam",
            chosen_option=0,
            is_correct=True,
            answered_at=datetime.now(tz=UTC),
        )
    )
    await db_session.commit()

    body = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()

    assert body["question_id"] == question.id


async def test_saved_practice_skips_a_question_with_3_practice_answers_today(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    capped = await _seed_question(db_session, catalog_number=1)
    under = await _seed_question(db_session, catalog_number=2)
    await _save(db_session, user, capped, under)
    for _ in range(3):
        await _practice_attempt(db_session, user, capped, is_correct=False)
    for _ in range(2):
        await _practice_attempt(db_session, user, under, is_correct=False)

    body = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()

    assert body["question_id"] == under.id


async def test_saved_practice_ends_with_no_more_when_every_saved_question_is_capped_today(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question = await _seed_question(db_session)
    await _save(db_session, user, question)
    for _ in range(3):
        await _practice_attempt(db_session, user, question, is_correct=False)

    body = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()

    assert body == {"no_more": True}


async def test_saved_practice_serves_the_least_recently_answered_first_never_answered_first(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    from datetime import UTC, datetime, timedelta

    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    answered_long_ago = await _seed_question(db_session, catalog_number=1)
    answered_recently = await _seed_question(db_session, catalog_number=2)
    never_b = await _seed_question(db_session, catalog_number=3)
    never_a = await _seed_question(db_session, catalog_number=4)
    # Saved in an order that differs from every expected order.
    await _save(db_session, user, never_a, answered_recently, never_b, answered_long_ago)
    now = datetime.now(tz=UTC)
    await _practice_attempt(
        db_session, user, answered_long_ago, is_correct=False, at=now - timedelta(days=5)
    )
    await _practice_attempt(
        db_session, user, answered_recently, is_correct=False, at=now - timedelta(minutes=5)
    )

    served = []
    for _ in range(4):
        body = (
            await client.get("/api/practice/next?source=saved", headers=_saved_headers())
        ).json()
        served.append(body["question_id"])
        await client.post(
            "/api/practice/answer",
            headers=_saved_headers(),
            json={"question_id": body["question_id"], "chosen_index": 1},  # wrong: stays in round
        )

    # Never answered first (ties by question id), then by the time of the last answer.
    assert served == [never_b.id, never_a.id, answered_long_ago.id, answered_recently.id]


async def test_saved_practice_uses_the_berlin_day_for_a_correct_answer_today(
    app, client, db_session, db_sessionmaker, fake_bot_token, monkeypatch
):
    from datetime import UTC, datetime

    import backend.api.routes.practice as practice_route

    # 2026-07-15 10:00 UTC is 12:00 in Berlin (UTC+2); the Berlin day began 2026-07-14 22:00 UTC.
    fixed_now = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)

    class _FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now

    monkeypatch.setattr(practice_route, "datetime", _FixedClock)
    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    after_midnight = await _seed_question(db_session, catalog_number=1)
    before_midnight = await _seed_question(db_session, catalog_number=2)
    await _save(db_session, user, after_midnight, before_midnight)
    # 00:30 Berlin today (22:30 UTC the day before), and 23:30 Berlin yesterday.
    await _practice_attempt(
        db_session,
        user,
        after_midnight,
        is_correct=True,
        at=datetime(2026, 7, 14, 22, 30, tzinfo=UTC),
    )
    await _practice_attempt(
        db_session,
        user,
        before_midnight,
        is_correct=True,
        at=datetime(2026, 7, 14, 21, 30, tzinfo=UTC),
    )

    body = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()

    assert body["question_id"] == before_midnight.id


async def test_saved_practice_skips_a_saved_question_outside_the_users_pool(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID, bundesland="BY")
    own = await _seed_question(db_session, catalog_number=1, scope="BY")
    foreign = await _seed_question(db_session, catalog_number=1, scope="BE")
    await _save(db_session, user, foreign, own)

    first = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()
    await client.post(
        "/api/practice/answer",
        headers=_saved_headers(),
        json={"question_id": own.id, "chosen_index": 0},  # correct: out of today's round
    )
    done = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()

    assert first["question_id"] == own.id
    assert done == {"no_more": True}


async def test_saved_practice_skips_an_answer_given_after_berlin_midnight_but_before_utc_midnight(
    app, client, db_session, db_sessionmaker, fake_bot_token, monkeypatch
):
    from datetime import UTC, datetime

    import backend.api.routes.practice as practice_route

    # 2026-07-15 10:00 UTC is 12:00 in Berlin (UTC+2). 22:30 UTC on the 14th is 00:30 Berlin
    # today: today in Berlin, but yesterday in UTC.
    fixed_now = datetime(2026, 7, 15, 10, 0, tzinfo=UTC)

    class _FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_now

    monkeypatch.setattr(practice_route, "datetime", _FixedClock)
    _override_session(app, db_sessionmaker)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question = await _seed_question(db_session)
    await _save(db_session, user, question)
    await _practice_attempt(
        db_session, user, question, is_correct=True, at=datetime(2026, 7, 14, 22, 30, tzinfo=UTC)
    )

    body = (await client.get("/api/practice/next?source=saved", headers=_saved_headers())).json()

    assert body == {"no_more": True}
