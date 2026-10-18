"""GET /api/questions/list: the Questions tab list with search, filter,
status and pill counts. Full stack through the ASGI TestClient."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.models import Attempt, Question, QuestionMark, SrsState, User
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data

AUTH_TG_ID = 555000444
NOW = datetime(2026, 10, 16, 12, tzinfo=UTC)


@pytest.fixture
def fake_bot_token(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", FAKE_BOT_TOKEN)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def authed(app, db_sessionmaker, fake_bot_token):
    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override
    return {"Authorization": f"tma {build_init_data(user_id=AUTH_TG_ID)}"}


async def _q(db_session, number, scope="general", text="Frage?") -> Question:
    q = Question(
        catalog_number=number,
        scope=scope,
        text_de=text,
        options=["A", "B", "C", "D"],
        correct_index=0,
        topic=None,
        image_path=None,
        image_credit=None,
        catalog_version="test",
    )
    db_session.add(q)
    await db_session.commit()
    await db_session.refresh(q)
    return q


async def _user(db_session, bundesland="BY") -> User:
    user = User(tg_user_id=AUTH_TG_ID, bundesland=bundesland, ui_lang="en")
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


async def _answer(db_session, user, question, correct, reps=0):
    db_session.add(
        Attempt(
            user_id=user.id,
            question_id=question.id,
            chosen_option=0 if correct else 1,
            is_correct=correct,
            answered_at=NOW,
        )
    )
    db_session.add(
        SrsState(
            user_id=user.id,
            question_id=question.id,
            reps=reps,
            due_at=NOW,
        )
    )
    await db_session.commit()


async def _get(client, headers, **params):
    response = await client.get("/api/questions/list", params=params, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


async def test_list_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override

    assert (await client.get("/api/questions/list")).status_code == 401


async def test_list_rows_follow_pool_order_and_carry_the_contract(client, db_session, authed):
    await _user(db_session, "BY")
    by2 = await _q(db_session, 2, "BY", "BY zwei")
    g2 = await _q(db_session, 2, "general", "G zwei")
    g1 = await _q(db_session, 1, "general", "G eins")
    await _q(db_session, 1, "BE", "other state")

    body = await _get(client, authed)

    assert [r["question_id"] for r in body["rows"]] == [g1.id, g2.id, by2.id]
    assert body["rows"][0] == {
        "question_id": g1.id,
        "index": 1,
        "scope": "general",
        "catalog_number": 1,
        "text_de": "G eins",
        "status": "not_seen",
        "streak": 0,
        "last_wrong": False,
        "marked": False,
    }
    assert [r["index"] for r in body["rows"]] == [1, 2, 3]
    assert body["counts"] == {"all": 3, "unseen": 3, "seen": 0}


async def test_status_and_counts_follow_the_attempt_history(client, db_session, authed):
    user = await _user(db_session)
    never, wrong, early, learned, lapsed = [await _q(db_session, n) for n in range(1, 6)]
    await _answer(db_session, user, wrong, correct=False)
    await _answer(db_session, user, early, correct=True, reps=2)
    await _answer(db_session, user, learned, correct=True, reps=3)
    await _answer(db_session, user, lapsed, correct=False, reps=0)
    db_session.add(QuestionMark(user_id=user.id, question_id=wrong.id))
    await db_session.commit()

    body = await _get(client, authed)

    by_id = {r["question_id"]: r for r in body["rows"]}
    assert by_id[never.id]["status"] == "not_seen"
    assert by_id[wrong.id]["status"] == "in_progress"
    assert by_id[early.id]["status"] == "in_progress"
    assert by_id[learned.id]["status"] == "learned"
    assert by_id[lapsed.id]["status"] == "in_progress"
    circles = {r["question_id"]: (r["streak"], r["last_wrong"]) for r in body["rows"]}
    assert circles == {
        never.id: (0, False),
        wrong.id: (0, True),
        early.id: (2, False),
        learned.id: (3, False),
        lapsed.id: (0, True),
    }
    assert by_id[wrong.id]["marked"] is True
    assert body["counts"] == {"all": 5, "unseen": 1, "seen": 4}


async def test_filter_unseen_and_seen_keep_counts_of_the_whole_pool(client, db_session, authed):
    user = await _user(db_session)
    a, b, c = [await _q(db_session, n) for n in (1, 2, 3)]
    await _answer(db_session, user, b, correct=True, reps=1)

    unseen = await _get(client, authed, filter="unseen")
    seen = await _get(client, authed, filter="seen")

    assert [r["question_id"] for r in unseen["rows"]] == [a.id, c.id]
    assert [r["question_id"] for r in seen["rows"]] == [b.id]
    assert unseen["counts"] == seen["counts"] == {"all": 3, "unseen": 2, "seen": 1}
    # the index addresses the browse order of the whole pool, not the filter
    assert seen["rows"][0]["index"] == 2


async def test_a_question_answered_only_in_an_exam_is_unseen(client, db_session, authed):
    user = await _user(db_session)
    practised, exam_only = await _q(db_session, 1), await _q(db_session, 2)
    await _answer(db_session, user, practised, correct=True, reps=1)
    db_session.add(
        Attempt(
            user_id=user.id, question_id=exam_only.id, mode="exam",
            chosen_option=0, is_correct=True, answered_at=NOW,
        )
    )
    await db_session.commit()

    unseen = await _get(client, authed, filter="unseen")
    dash = (await client.get("/api/me/dashboard", headers=authed)).json()

    assert [r["question_id"] for r in unseen["rows"]] == [exam_only.id]
    row = unseen["rows"][0]
    assert (row["status"], row["streak"], row["last_wrong"]) == ("not_seen", 0, False)
    assert unseen["counts"] == {"all": 2, "unseen": 1, "seen": 1}
    assert dash["explored_count"] == 1


async def test_unknown_filter_is_rejected(client, db_session, authed):
    await _user(db_session)

    response = await client.get("/api/questions/list?filter=bogus", headers=authed)

    assert response.status_code == 422


async def test_seen_count_equals_dashboard_explored_count(client, db_session, authed):
    user = await _user(db_session, "BY")
    g = await _q(db_session, 1)
    by = await _q(db_session, 1, "BY")
    other = await _q(db_session, 1, "BE")
    for q in (g, by, other):
        await _answer(db_session, user, q, correct=True, reps=1)
    # a second attempt on the same question must not count twice
    await _answer_again(db_session, user, g)

    listing = await _get(client, authed)
    dash = (await client.get("/api/me/dashboard", headers=authed)).json()

    assert listing["counts"]["seen"] == dash["explored_count"] == 2
    assert listing["counts"]["all"] == dash["pool_size"] == 2


async def _answer_again(db_session, user, question):
    db_session.add(
        Attempt(
            user_id=user.id, question_id=question.id, chosen_option=0, is_correct=True,
            answered_at=NOW,
        )
    )
    await db_session.commit()


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("partei", ["Welche Partei wählt man?"]),
        ("PARTEI", ["Welche Partei wählt man?"]),
        # umlauts: the typed letter may be a, ae or ä
        ("waehlt", ["Welche Partei wählt man?"]),
        ("wahlt", ["Welche Partei wählt man?"]),
        ("wählt", ["Welche Partei wählt man?"]),
        ("WÄHLT", ["Welche Partei wählt man?"]),
        ("ueber", ["Über die Straße"]),
        ("uber", ["Über die Straße"]),
        ("über", ["Über die Straße"]),
        # sharp s
        ("strasse", ["Über die Straße"]),
        ("straße", ["Über die Straße"]),
        # the digraph spelling of a longer phrase
        ("ueber die", ["Über die Straße"]),
        ("zzz", []),
        ("  partei  ", ["Welche Partei wählt man?"]),
    ],
)
async def test_search_matches_german_text_ignoring_case_and_umlauts(
    client, db_session, authed, query, expected
):
    await _user(db_session)
    await _q(db_session, 1, text="Welche Partei wählt man?")
    await _q(db_session, 2, text="Über die Straße")
    await _q(db_session, 3, text="Unrelated")

    body = await _get(client, authed, q=query)

    assert [r["text_de"] for r in body["rows"]] == expected
    assert body["counts"]["all"] == 3  # pills do not change with the search


async def test_search_by_catalog_number(client, db_session, authed):
    await _user(db_session, "BY")
    for n in (4, 43, 143):
        await _q(db_session, n, text="Text")
    await _q(db_session, 43, "BY", "Bayern Text")
    await _q(db_session, 5, text="Im Jahr 43 vor Christus")

    body = await _get(client, authed, q="43")
    hashed = await _get(client, authed, q="#43")

    # number prefix (43), plus text hits (the "43" in text); order = pool order
    assert [(r["scope"], r["catalog_number"]) for r in body["rows"]] == [
        ("general", 5),
        ("general", 43),
        ("BY", 43),
    ]
    assert [r["catalog_number"] for r in hashed["rows"]] == [43, 43]


async def test_search_combines_with_filter(client, db_session, authed):
    user = await _user(db_session)
    a = await _q(db_session, 1, text="Partei A")
    await _q(db_session, 2, text="Partei B")
    await _answer(db_session, user, a, correct=False)

    body = await _get(client, authed, q="partei", filter="unseen")

    assert [r["catalog_number"] for r in body["rows"]] == [2]


async def test_long_text_is_cut_to_a_preview(client, db_session, authed):
    await _user(db_session)
    await _q(db_session, 1, text="wort " * 200)

    body = await _get(client, authed)

    preview = body["rows"][0]["text_de"]
    assert len(preview) <= 200
    assert preview.endswith("…")


@pytest.mark.parametrize("query", ["#", "#  ", " # "])
async def test_a_lone_hash_is_no_search(client, db_session, authed, query):
    await _user(db_session)
    await _q(db_session, 1)
    await _q(db_session, 2)

    body = await _get(client, authed, q=query)

    assert len(body["rows"]) == 2


# Pins behaviour (guards against a regression); it was not written as a red test.
async def test_number_search_takes_ascii_digits_only(client, db_session, authed):
    await _user(db_session)
    await _q(db_session, 4, text="Eins")
    await _q(db_session, 5, text="Zwei ٤")  # Arabic-indic digit four in the text

    # "٤" is a digit for str.isdigit, but is not a catalog number: text only
    body = await _get(client, authed, q="٤")
    hashed = await _get(client, authed, q="#٤")

    assert [r["catalog_number"] for r in body["rows"]] == [5]
    assert hashed["rows"] == []


async def test_query_longer_than_100_characters_is_rejected(client, db_session, authed):
    await _user(db_session)

    ok = await client.get("/api/questions/list", params={"q": "a" * 100}, headers=authed)
    too_long = await client.get("/api/questions/list", params={"q": "a" * 101}, headers=authed)

    assert ok.status_code == 200
    assert too_long.status_code == 422
