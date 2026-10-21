"""POST /api/exam/start, GET /api/exam/state, POST /api/exam/answer (issue
#11, part A): Mini App exam lifecycle over REST. Mirrors
backend.bot.handlers.exam's resume/ownership/finalize semantics; see that
module and tests/test_exam.py for the bot-side behavior this parallels.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.exam import (
    EXAM_GENERAL_COUNT,
    EXAM_PASS_MARK,
    EXAM_QUESTION_COUNT,
    EXAM_STATE_COUNT,
    MAX_MISSED_LISTED,
)
from backend.core.models import (
    Attempt,
    ExamSession,
    Explanation,
    Question,
    QuestionTranslation,
    SrsState,
    User,
)
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data

AUTH_TG_ID = 555000222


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
    for q in questions:
        await db_session.refresh(q)
    return questions


async def _seed_pool(db_session, bundesland: str = "BY") -> list[Question]:
    general = await _seed_questions(db_session, "general", EXAM_GENERAL_COUNT)
    state = await _seed_questions(db_session, bundesland, EXAM_STATE_COUNT)
    return general + state


async def _seed_user(db_session, tg_user_id: int, **overrides) -> User:
    defaults = dict(bundesland="BY", ui_lang="de", translation_lang="none", show_translations=True)
    defaults.update(overrides)
    user = User(tg_user_id=tg_user_id, **defaults)
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _make_exam_session(
    db_session, user: User, question_ids: list[int], answers: dict, started_at=None
) -> ExamSession:
    exam_session = ExamSession(
        user_id=user.id,
        bundesland=user.bundesland,
        question_ids=question_ids,
        answers=answers,
        started_at=started_at or datetime.now(tz=UTC),
    )
    db_session.add(exam_session)
    await db_session.commit()
    await db_session.refresh(exam_session)
    return exam_session


async def _make_finished_exam_session(
    db_session, user: User, question_ids: list[int], answers: dict, score: int, passed: bool
) -> ExamSession:
    exam_session = ExamSession(
        user_id=user.id,
        bundesland=user.bundesland,
        question_ids=question_ids,
        answers=answers,
        started_at=datetime.now(tz=UTC),
        finished_at=datetime.now(tz=UTC),
        score=score,
        passed=passed,
    )
    db_session.add(exam_session)
    await db_session.commit()
    await db_session.refresh(exam_session)
    return exam_session


def _auth_headers(tg_user_id: int) -> dict:
    return {"Authorization": f"tma {build_init_data(user_id=tg_user_id)}"}


# --- POST /api/exam/start -------------------------------------------------------


async def test_exam_start_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.post("/api/exam/start")

    assert response.status_code == 401


async def test_exam_start_without_bundesland_is_409(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID, bundesland=None)

    response = await client.post("/api/exam/start", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 409


async def test_exam_start_draws_new_session_with_full_composition(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_pool(db_session)
    await _seed_user(db_session, AUTH_TG_ID)

    response = await client.post("/api/exam/start", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    body = response.json()
    assert body["active"] is True
    assert body["question_count"] == EXAM_QUESTION_COUNT
    assert body["current_index"] == 0
    assert len(body["questions"]) == EXAM_QUESTION_COUNT
    assert all(q["translation"] is None for q in body["questions"])
    assert not {"status", "streak", "last_wrong"} & (set(body) | set(body["questions"][0]))

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert len(sessions) == 1
    assert len(sessions[0].question_ids) == EXAM_QUESTION_COUNT
    assert body["session_id"] == sessions[0].id

    expires_at = datetime.fromisoformat(body["expires_at"])
    assert abs((expires_at - (sessions[0].started_at + timedelta(minutes=60))).total_seconds()) < 2


async def test_exam_state_never_shuffles_a_placeholder_image_question(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    # Pin the placeholder-options image question to a known index (0) by
    # building the session's question_ids directly, rather than relying on
    # draw_exam_questions' shuffled draw order landing on it.
    placeholder = Question(
        catalog_number=1,
        scope="general",
        text_de="Welche Zahl zeigt den Bundesadler?",
        options=["1", "2", "3", "4"],
        correct_index=2,
        topic=None,
        image_path="images/general_021.png",
        image_credit=None,
        catalog_version="test",
    )
    db_session.add(placeholder)
    await db_session.commit()
    await db_session.refresh(placeholder)
    rest = await _seed_questions(db_session, "general", EXAM_QUESTION_COUNT - 1, start=2)
    user = await _seed_user(db_session, AUTH_TG_ID)
    await _make_exam_session(db_session, user, [placeholder.id] + [q.id for q in rest], {})

    response = await client.get("/api/exam/state", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    question = response.json()["questions"][0]
    assert [o["index"] for o in question["options"]] == [0, 1, 2, 3]
    assert question["image_url"] == "/images/general_021.png"


async def test_exam_start_resumes_in_progress_session(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(5)}
    existing = await _make_exam_session(db_session, user, question_ids, answers)

    response = await client.post("/api/exam/start", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == existing.id
    assert body["current_index"] == 5

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert len(sessions) == 1  # resumed, not duplicated


async def test_exam_start_finalizes_expired_session_and_draws_a_new_one(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]
    started = datetime.now(tz=UTC) - timedelta(minutes=61)
    stale = await _make_exam_session(db_session, user, question_ids, {}, started_at=started)

    response = await client.post("/api/exam/start", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] != stale.id

    await db_session.refresh(stale)
    assert stale.finished_at is not None  # the stale session got finalized

    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert len(sessions) == 2


# --- GET /api/exam/state ---------------------------------------------------------


async def test_exam_state_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.get("/api/exam/state")

    assert response.status_code == 401


async def test_exam_state_inactive_when_no_session(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID)

    response = await client.get("/api/exam/state", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    assert response.json() == {"active": False, "last_result": None}


async def test_exam_state_returns_in_progress_payload_matching_start(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(3)}
    existing = await _make_exam_session(db_session, user, question_ids, answers)

    response = await client.get("/api/exam/state", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    body = response.json()
    assert body["active"] is True
    assert body["session_id"] == existing.id
    assert body["current_index"] == 3
    assert body["question_count"] == EXAM_QUESTION_COUNT
    assert body["answers"] == {"0": 0, "1": 0, "2": 0}
    assert [q["question_id"] for q in body["questions"]] == question_ids


async def test_exam_option_order_is_stable_across_start_and_repeated_state_calls(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    """Leaving and returning (POST /start resumes) or reloading (GET /state)
    must not reshuffle any question's options."""
    _override_session(app, db_sessionmaker)
    await _seed_pool(db_session)
    await _seed_user(db_session, AUTH_TG_ID)

    def option_orders(body: dict) -> list[list[int]]:
        return [[o["index"] for o in q["options"]] for q in body["questions"]]

    started = (await client.post("/api/exam/start", headers=_auth_headers(AUTH_TG_ID))).json()
    answered = await client.post(
        "/api/exam/answer",
        json={"session_id": started["session_id"], "index": 4, "chosen_index": 1},
        headers=_auth_headers(AUTH_TG_ID),
    )
    assert answered.status_code == 200
    reloads = [
        (await client.get("/api/exam/state", headers=_auth_headers(AUTH_TG_ID))).json()
        for _ in range(3)
    ]
    resumed = (await client.post("/api/exam/start", headers=_auth_headers(AUTH_TG_ID))).json()

    expected = option_orders(started)
    # 33 shuffled 4-option questions: the odds that all are the identity are nil.
    assert any(order != [0, 1, 2, 3] for order in expected)
    for body in [*reloads, resumed]:
        assert body["session_id"] == started["session_id"]
        assert option_orders(body) == expected
        assert [q["question_id"] for q in body["questions"]] == [
            q["question_id"] for q in started["questions"]
        ]


async def test_exam_state_expired_session_is_finalized_and_result_surfaced(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]
    started = datetime.now(tz=UTC) - timedelta(minutes=61)
    exam_session = await _make_exam_session(db_session, user, question_ids, {}, started_at=started)

    response = await client.get("/api/exam/state", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    body = response.json()
    assert body["active"] is False
    # The timeout result is reachable over REST (part B's result screen after
    # the countdown hits zero / a 410): same shape as the 33rd-answer response.
    assert body["last_result"]["finished"] is True
    assert body["last_result"]["score"] == 0  # nothing answered before expiry
    assert body["last_result"]["passed"] is False
    assert body["last_result"]["pass_mark"] == EXAM_PASS_MARK
    assert body["last_result"]["question_count"] == EXAM_QUESTION_COUNT
    assert len(body["last_result"]["weakest"]) == MAX_MISSED_LISTED

    await db_session.refresh(exam_session)
    assert exam_session.finished_at is not None


async def test_exam_state_surfaces_last_result_of_most_recent_finished_exam(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(20)}  # 20 correct (correct_index=0), 13 unanswered
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)
    exam_session.score = 20
    exam_session.passed = True
    exam_session.finished_at = datetime.now(tz=UTC)
    await db_session.commit()

    response = await client.get("/api/exam/state", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    body = response.json()
    assert body["active"] is False
    assert body["last_result"]["finished"] is True
    assert body["last_result"]["score"] == 20
    assert body["last_result"]["passed"] is True
    # Issue #26: the Mini App reopens this result with no active payload
    # first, so the count it renders "score/total" against must ride here.
    assert body["last_result"]["question_count"] == EXAM_QUESTION_COUNT


# --- POST /api/exam/answer -------------------------------------------------------


async def test_exam_answer_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.post(
        "/api/exam/answer", json={"session_id": 1, "index": 0, "chosen_index": 0}
    )

    assert response.status_code == 401


async def test_exam_answer_404_for_nonexistent_session(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID)

    response = await client.post(
        "/api/exam/answer",
        json={"session_id": 999999, "index": 0, "chosen_index": 0},
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 404


async def test_exam_answer_404_for_someone_elses_session(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    owner = await _seed_user(db_session, AUTH_TG_ID)
    await _seed_user(db_session, AUTH_TG_ID + 1)
    exam_session = await _make_exam_session(db_session, owner, [q.id for q in questions], {})

    response = await client.post(
        "/api/exam/answer",
        json={"session_id": exam_session.id, "index": 0, "chosen_index": 0},
        headers=_auth_headers(AUTH_TG_ID + 1),
    )

    assert response.status_code == 404
    await db_session.refresh(exam_session)
    assert exam_session.answers == {}


async def test_exam_answer_records_attempt_with_no_srs_row(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})

    response = await client.post(
        "/api/exam/answer",
        json={"session_id": exam_session.id, "index": 0, "chosen_index": 0},
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 200
    assert response.json() == {"session_id": exam_session.id, "answers": {"0": 0}}

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert attempts[0].mode == "exam"
    assert attempts[0].user_id == user.id

    srs_rows = (await db_session.execute(select(SrsState))).scalars().all()
    assert srs_rows == []  # exam mode never touches SRS

    await db_session.refresh(exam_session)
    assert exam_session.answers == {"0": 0}


async def test_exam_answer_leaves_the_practice_streak_and_circles_unchanged(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    reviewed = datetime(2026, 7, 9, 12, 0, tzinfo=UTC)
    db_session.add(
        SrsState(
            user_id=user.id, question_id=questions[0].id, reps=2, interval_days=1,
            due_at=reviewed + timedelta(days=1), last_reviewed_at=reviewed,
        )
    )
    await db_session.commit()
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})

    response = await client.post(
        "/api/exam/answer",
        json={"session_id": exam_session.id, "index": 0, "chosen_index": 1},  # wrong
        headers=_auth_headers(AUTH_TG_ID),
    )
    assert response.status_code == 200

    state = (await db_session.execute(select(SrsState))).scalar_one()
    await db_session.refresh(state)
    assert (state.reps, state.last_reviewed_at, state.due_at) == (
        2, reviewed, reviewed + timedelta(days=1),
    )
    rows = (
        await client.get("/api/questions/list", headers=_auth_headers(AUTH_TG_ID))
    ).json()["rows"]
    row = next(r for r in rows if r["question_id"] == questions[0].id)
    assert (row["streak"], row["last_wrong"]) == (2, False)


async def test_exam_answer_change_overwrites_the_answer_and_keeps_one_attempt(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})

    def submit(chosen_index: int):
        return client.post(
            "/api/exam/answer",
            json={"session_id": exam_session.id, "index": 0, "chosen_index": chosen_index},
            headers=_auth_headers(AUTH_TG_ID),
        )

    assert (await submit(0)).status_code == 200
    changed = await submit(2)

    assert changed.status_code == 200
    assert changed.json()["answers"] == {"0": 2}
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    assert (attempts[0].chosen_option, attempts[0].is_correct) == (2, False)
    await db_session.refresh(exam_session)
    assert exam_session.answers == {"0": 2}


async def test_exam_answer_out_of_order_indices_are_saved(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})

    for index in (5, 2):
        response = await client.post(
            "/api/exam/answer",
            json={"session_id": exam_session.id, "index": index, "chosen_index": 1},
            headers=_auth_headers(AUTH_TG_ID),
        )
        assert response.status_code == 200

    assert response.json()["answers"] == {"5": 1, "2": 1}
    await db_session.refresh(exam_session)
    assert exam_session.answers == {"5": 1, "2": 1}
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert sorted(a.question_id for a in attempts) == [questions[2].id, questions[5].id]


async def test_exam_answer_never_includes_translation_even_when_user_prefers_one(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    db_session.add(
        QuestionTranslation(
            question_id=questions[1].id, lang="ru", text="...", options=["a", "b", "c", "d"]
        )
    )
    await db_session.commit()
    user = await _seed_user(db_session, AUTH_TG_ID, translation_lang="ru", show_translations=True)
    await _make_exam_session(db_session, user, [q.id for q in questions], {"0": 0})

    response = await client.get("/api/exam/state", headers=_auth_headers(AUTH_TG_ID))

    assert response.json()["questions"][1]["translation"] is None


async def test_exam_answer_after_expiry_is_410_and_finalizes(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    started = datetime.now(tz=UTC) - timedelta(minutes=61)
    exam_session = await _make_exam_session(
        db_session, user, [q.id for q in questions], {}, started_at=started
    )

    response = await client.post(
        "/api/exam/answer",
        json={"session_id": exam_session.id, "index": 0, "chosen_index": 0},
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 410

    await db_session.refresh(exam_session)
    assert exam_session.finished_at is not None
    assert exam_session.answers == {}  # the too-late answer is not recorded

    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []


async def test_exam_answer_on_already_finished_session_is_rejected(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})
    exam_session.finished_at = datetime.now(tz=UTC)
    exam_session.score = 10
    exam_session.passed = False
    await db_session.commit()

    response = await client.post(
        "/api/exam/answer",
        json={"session_id": exam_session.id, "index": 0, "chosen_index": 0},
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 410
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []


@pytest.mark.parametrize("chosen_index", [-1, 4])
async def test_exam_answer_422_for_out_of_range_chosen_index(
    app, client, db_session, db_sessionmaker, fake_bot_token, chosen_index
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})

    response = await client.post(
        "/api/exam/answer",
        json={"session_id": exam_session.id, "index": 0, "chosen_index": chosen_index},
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 422


async def test_exam_answer_on_the_last_question_does_not_finish_the_exam(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT - 1)}
    exam_session = await _make_exam_session(db_session, user, question_ids, answers)

    response = await client.post(
        "/api/exam/answer",
        json={
            "session_id": exam_session.id,
            "index": EXAM_QUESTION_COUNT - 1,
            "chosen_index": 0,
        },
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 200
    assert len(response.json()["answers"]) == EXAM_QUESTION_COUNT
    await db_session.refresh(exam_session)
    assert exam_session.finished_at is None
    state = await client.get("/api/exam/state", headers=_auth_headers(AUTH_TG_ID))
    assert state.json()["active"] is True


# --- GET /api/exam/review (issue #22) ---------------------------------------------


async def test_exam_review_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.get("/api/exam/review")

    assert response.status_code == 401


async def test_exam_review_404_when_the_user_never_finished_an_exam(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    await _seed_user(db_session, AUTH_TG_ID)

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 404


async def test_exam_review_404_when_only_an_in_progress_session_exists(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    await _make_exam_session(db_session, user, [q.id for q in questions], {})

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 404


async def test_exam_review_empty_items_on_a_perfect_score(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT)}
    await _make_finished_exam_session(
        db_session, user, [q.id for q in questions], answers, score=EXAM_QUESTION_COUNT, passed=True
    )

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    assert response.json() == {"items": []}


async def test_exam_review_lists_missed_questions_with_indices(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]
    # index 0: correct; index 1: wrong (chose 2); index 2: unanswered
    answers = {"0": 0, "1": 2, **{str(i): 0 for i in range(3, EXAM_QUESTION_COUNT)}}
    await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=31, passed=True
    )

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 2

    wrong, unanswered = items
    assert wrong["question"]["question_id"] == questions[1].id
    assert wrong["chosen_index"] == 2
    assert wrong["correct_index"] == 0

    assert unanswered["question"]["question_id"] == questions[2].id
    assert unanswered["chosen_index"] is None
    assert unanswered["correct_index"] == 0


async def test_exam_review_question_payload_is_unshuffled_identity_order(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(1, EXAM_QUESTION_COUNT)}  # only index 0 missed
    await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=32, passed=True
    )

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID))

    question = response.json()["items"][0]["question"]
    assert [o["index"] for o in question["options"]] == [0, 1, 2, 3]
    assert question["translation"] is None  # exam surfaces never carry a translation


async def test_exam_review_never_includes_translation_even_when_user_prefers_one(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    db_session.add(
        QuestionTranslation(
            question_id=questions[0].id, lang="ru", text="...", options=["a", "b", "c", "d"]
        )
    )
    await db_session.commit()
    user = await _seed_user(
        db_session, AUTH_TG_ID, translation_lang="ru", show_translations=True
    )
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(1, EXAM_QUESTION_COUNT)}
    await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=32, passed=True
    )

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID))

    assert response.json()["items"][0]["question"]["translation"] is None


async def test_exam_review_includes_explanation_in_the_users_language(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    db_session.add(
        Explanation(question_id=questions[0].id, lang="ru", why="Причина", hint="Подсказка")
    )
    await db_session.commit()
    user = await _seed_user(db_session, AUTH_TG_ID, translation_lang="ru")
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(1, EXAM_QUESTION_COUNT)}
    await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=32, passed=True
    )

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID))

    assert response.json()["items"][0]["explanation"] == {
        "why": "Причина",
        "hint": "Подсказка",
    }


async def test_exam_review_explanation_is_null_when_none_generated(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)  # no Explanation rows seeded
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]
    answers = {str(i): 0 for i in range(1, EXAM_QUESTION_COUNT)}
    await _make_finished_exam_session(
        db_session, user, question_ids, answers, score=32, passed=True
    )

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID))

    assert response.json()["items"][0]["explanation"] is None


async def test_exam_review_uses_the_most_recently_finished_session(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    question_ids = [q.id for q in questions]

    older = await _make_finished_exam_session(
        db_session, user, question_ids, {}, score=0, passed=False
    )
    older.finished_at = datetime.now(tz=UTC) - timedelta(hours=1)
    await db_session.commit()

    newer_answers = {str(i): 0 for i in range(1, EXAM_QUESTION_COUNT)}  # only index 0 missed
    await _make_finished_exam_session(
        db_session, user, question_ids, newer_answers, score=32, passed=True
    )

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID))

    assert len(response.json()["items"]) == 1  # the newer (mostly-correct) session's, not older's


async def test_exam_review_only_returns_the_requesting_users_own_session(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    owner = await _seed_user(db_session, AUTH_TG_ID)
    await _seed_user(db_session, AUTH_TG_ID + 1)
    question_ids = [q.id for q in questions]
    await _make_finished_exam_session(db_session, owner, question_ids, {}, score=0, passed=False)

    response = await client.get("/api/exam/review", headers=_auth_headers(AUTH_TG_ID + 1))

    assert response.status_code == 404


# --- Concurrent submits ----------------------------------------------------------


async def test_exam_answer_two_concurrent_submits_of_one_index_store_one_answer(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})

    def submit(chosen_index: int):
        return client.post(
            "/api/exam/answer",
            json={"session_id": exam_session.id, "index": 0, "chosen_index": chosen_index},
            headers=_auth_headers(AUTH_TG_ID),
        )

    responses = await asyncio.gather(submit(1), submit(2))

    assert [r.status_code for r in responses] == [200, 200]
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert len(attempts) == 1
    await db_session.refresh(exam_session)
    assert exam_session.answers == {"0": attempts[0].chosen_option}


async def test_exam_answer_concurrent_submits_of_different_indices_keep_both(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})

    def submit(index: int):
        return client.post(
            "/api/exam/answer",
            json={"session_id": exam_session.id, "index": index, "chosen_index": 3},
            headers=_auth_headers(AUTH_TG_ID),
        )

    responses = await asyncio.gather(submit(3), submit(7))

    assert [r.status_code for r in responses] == [200, 200]
    await db_session.refresh(exam_session)
    assert exam_session.answers == {"3": 3, "7": 3}


# --- POST /api/exam/finish ---------------------------------------------------------


async def test_exam_finish_scores_the_last_saved_answers_and_unanswered_as_wrong(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    # 0..17 answered correctly (correct_index=0), 18..32 unanswered.
    answers = {str(i): 0 for i in range(18)}
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], answers)
    # Change two answers to wrong ones: the last saved answer counts.
    for index in (0, 1):
        changed = await client.post(
            "/api/exam/answer",
            json={"session_id": exam_session.id, "index": index, "chosen_index": 3},
            headers=_auth_headers(AUTH_TG_ID),
        )
        assert changed.status_code == 200

    response = await client.post(
        "/api/exam/finish",
        json={"session_id": exam_session.id},
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 200
    body = response.json()
    assert (body["finished"], body["score"], body["passed"]) == (True, 16, False)
    await db_session.refresh(exam_session)
    assert exam_session.finished_at is not None
    assert exam_session.score == 16
    state = await client.get("/api/exam/state", headers=_auth_headers(AUTH_TG_ID))
    assert state.json()["active"] is False


async def test_exam_finish_404_for_someone_elses_session(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    await _seed_user(db_session, AUTH_TG_ID)
    other = await _seed_user(db_session, AUTH_TG_ID + 1)
    exam_session = await _make_exam_session(db_session, other, [q.id for q in questions], {})

    response = await client.post(
        "/api/exam/finish",
        json={"session_id": exam_session.id},
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 404
    await db_session.refresh(exam_session)
    assert exam_session.finished_at is None


async def test_exam_finish_on_an_already_finished_session_is_410(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    exam_session = await _make_finished_exam_session(
        db_session, user, [q.id for q in questions], {}, score=0, passed=False
    )

    response = await client.post(
        "/api/exam/finish",
        json={"session_id": exam_session.id},
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 410


async def test_exam_finish_on_an_expired_session_returns_the_result(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    started = datetime.now(tz=UTC) - timedelta(minutes=61)
    exam_session = await _make_exam_session(
        db_session, user, [q.id for q in questions], {"0": 0}, started_at=started
    )

    response = await client.post(
        "/api/exam/finish",
        json={"session_id": exam_session.id},
        headers=_auth_headers(AUTH_TG_ID),
    )

    assert response.status_code == 200
    assert response.json()["score"] == 1
    await db_session.refresh(exam_session)
    assert exam_session.finished_at is not None


async def test_save_exam_answer_refuses_a_session_finished_after_it_was_loaded(
    db_session, db_sessionmaker
):
    from backend.core.exam import save_exam_answer

    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    exam_session = await _make_exam_session(db_session, user, [q.id for q in questions], {})
    async with db_sessionmaker() as other:
        finished_elsewhere = await other.get(ExamSession, exam_session.id)
        finished_elsewhere.finished_at = datetime.now(tz=UTC)
        await other.commit()

    saved = await save_exam_answer(db_session, exam_session, 0, 0)

    assert saved is False
    assert exam_session.answers == {}
    attempts = (await db_session.execute(select(Attempt))).scalars().all()
    assert attempts == []


async def test_exam_start_resumes_a_fully_answered_unexpired_session(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    questions = await _seed_pool(db_session)
    user = await _seed_user(db_session, AUTH_TG_ID)
    answers = {str(i): 0 for i in range(EXAM_QUESTION_COUNT)}
    existing = await _make_exam_session(db_session, user, [q.id for q in questions], answers)

    response = await client.post("/api/exam/start", headers=_auth_headers(AUTH_TG_ID))

    assert response.status_code == 200
    body = response.json()
    assert body["session_id"] == existing.id
    assert body["current_index"] == EXAM_QUESTION_COUNT - 1
    assert len(body["answers"]) == EXAM_QUESTION_COUNT
    await db_session.refresh(existing)
    assert existing.finished_at is None
    sessions = (await db_session.execute(select(ExamSession))).scalars().all()
    assert len(sessions) == 1
