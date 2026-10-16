"""GET/PATCH /api/me/settings (issue #16, design §6): Mini App settings
screen. Exercises the full stack (initData auth + whitelist validation)
through the ASGI TestClient, plus cross-surface proof that a PATCH here
changes what the bot serves next (same `users` row) - see
backend/api/routes/settings.py for the documented JSON contract.
"""

from __future__ import annotations

from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import select

from backend.core.config import get_settings
from backend.core.db import get_session
from backend.core.models import Question, QuestionTranslation, SrsState, User
from backend.core.reminders import REMINDER_HOUR_CHOICES, due_for_reminder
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


async def test_get_settings_requires_auth(app, client, db_session, db_sessionmaker, fake_bot_token):
    _override_session(app, db_sessionmaker)

    response = await client.get("/api/me/settings")

    assert response.status_code == 401


async def test_get_settings_returns_defaults_for_new_user(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=111)

    response = await client.get("/api/me/settings", headers={"Authorization": f"tma {init_data}"})

    assert response.status_code == 200
    assert response.json() == {
        "ui_lang": None,
        "translation_lang": None,
        "show_translations": True,
        "bundesland": None,
        "reminder_time": None,
        "reminder_hour_choices": REMINDER_HOUR_CHOICES,
        "auto_mark_wrong": True,
        "auto_unmark_correct": True,
        "bg_color": None,
    }


async def test_get_settings_reflects_existing_values(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user = User(
        tg_user_id=222,
        ui_lang="ru",
        translation_lang="en",
        show_translations=False,
        bundesland="BY",
        reminder_time=time(8, 0),
    )
    db_session.add(user)
    await db_session.commit()

    init_data = build_init_data(user_id=222)
    response = await client.get("/api/me/settings", headers={"Authorization": f"tma {init_data}"})

    assert response.status_code == 200
    body = response.json()
    assert body["ui_lang"] == "ru"
    assert body["translation_lang"] == "en"
    assert body["show_translations"] is False
    assert body["bundesland"] == "BY"
    assert body["reminder_time"] == "08:00"


async def test_patch_settings_updates_only_the_given_fields(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    user = User(tg_user_id=333, ui_lang="de", translation_lang="none", bundesland="BW")
    db_session.add(user)
    await db_session.commit()

    init_data = build_init_data(user_id=333)
    response = await client.patch(
        "/api/me/settings",
        json={"show_translations": False},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["show_translations"] is False
    # untouched fields survive the partial update
    assert body["ui_lang"] == "de"
    assert body["translation_lang"] == "none"
    assert body["bundesland"] == "BW"


async def test_patch_settings_rejects_invalid_ui_lang(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=444)

    response = await client.patch(
        "/api/me/settings",
        json={"ui_lang": "fr"},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


async def test_patch_settings_rejects_invalid_translation_lang(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=555)

    response = await client.patch(
        "/api/me/settings",
        json={"translation_lang": "fr"},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


async def test_patch_settings_rejects_invalid_bundesland(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=666)

    response = await client.patch(
        "/api/me/settings",
        json={"bundesland": "XX"},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


async def test_patch_settings_rejects_reminder_time_off_the_preset_hours(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=777)

    response = await client.patch(
        "/api/me/settings",
        json={"reminder_time": "09:30"},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


async def test_patch_settings_accepts_a_preset_reminder_hour_and_null_to_opt_out(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=888)

    set_response = await client.patch(
        "/api/me/settings",
        json={"reminder_time": "20:00"},
        headers={"Authorization": f"tma {init_data}"},
    )
    assert set_response.status_code == 200
    assert set_response.json()["reminder_time"] == "20:00"

    off_response = await client.patch(
        "/api/me/settings",
        json={"reminder_time": None},
        headers={"Authorization": f"tma {init_data}"},
    )
    assert off_response.status_code == 200
    assert off_response.json()["reminder_time"] is None


async def test_patch_translation_lang_changes_next_practice_translation(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    """Acceptance criterion: changing translation_lang in the Mini App
    changes what the bot serves next - proven end-to-end via the practice
    API, which mirrors the bot handler's translations_enabled() rule.
    """
    _override_session(app, db_sessionmaker)
    question = await _seed_question(db_session)
    db_session.add(
        QuestionTranslation(
            question_id=question.id, lang="en", text="Question?", options=["A", "B", "C", "D"]
        )
    )
    await db_session.commit()

    init_data = build_init_data(user_id=999)
    headers = {"Authorization": f"tma {init_data}"}

    before = await client.get("/api/practice/next", headers=headers)
    assert before.json()["translation"] is None

    patch_response = await client.patch(
        "/api/me/settings", json={"translation_lang": "en"}, headers=headers
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["translation_lang"] == "en"

    after = await client.get("/api/practice/next", headers=headers)
    translation = after.json()["translation"]
    assert translation["text"] == "Question?"
    # option display order is shuffled per-presentation (issue #15); just
    # check the (index, text) pairs are the untranslated set, unordered.
    assert {(o["index"], o["text"]) for o in translation["options"]} == {
        (0, "A"),
        (1, "B"),
        (2, "C"),
        (3, "D"),
    }


async def test_patch_bundesland_changes_next_practice_pool(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    """Acceptance criterion: changing Bundesland in the Mini App changes
    what the bot serves next - proven end-to-end via the practice API
    (pick_next_question's pool is general + the user's Bundesland).
    """
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session, catalog_number=1, scope="BY", text_de="Bayern-Frage?")

    init_data = build_init_data(user_id=1010)
    headers = {"Authorization": f"tma {init_data}"}

    before = await client.get("/api/practice/next", headers=headers)
    assert before.json() == {"no_more": True}

    patch_response = await client.patch(
        "/api/me/settings", json={"bundesland": "BY"}, headers=headers
    )
    assert patch_response.status_code == 200
    assert patch_response.json()["bundesland"] == "BY"

    after = await client.get("/api/practice/next", headers=headers)
    assert after.json()["no_more"] is False
    assert after.json()["scope"] == "BY"


async def test_patch_bundesland_does_not_wipe_srs_state(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    """Acceptance criterion: changing Bundesland must not wipe SRS
    progress - it only changes the pool going forward.
    """
    _override_session(app, db_sessionmaker)
    await _seed_question(db_session)

    init_data = build_init_data(user_id=1111)
    headers = {"Authorization": f"tma {init_data}"}

    next_response = await client.get("/api/practice/next", headers=headers)
    question_id = next_response.json()["question_id"]
    answer_response = await client.post(
        "/api/practice/answer",
        json={"question_id": question_id, "chosen_index": 0},
        headers=headers,
    )
    assert answer_response.status_code == 200

    result = await db_session.execute(select(User).where(User.tg_user_id == 1111))
    user = result.scalar_one()
    srs_before = (
        (await db_session.execute(select(SrsState).where(SrsState.user_id == user.id)))
        .scalars()
        .all()
    )
    assert len(srs_before) == 1

    patch_response = await client.patch(
        "/api/me/settings", json={"bundesland": "BY"}, headers=headers
    )
    assert patch_response.status_code == 200

    srs_after = (
        (await db_session.execute(select(SrsState).where(SrsState.user_id == user.id)))
        .scalars()
        .all()
    )
    assert len(srs_after) == 1
    assert srs_after[0].id == srs_before[0].id


async def test_patch_reminder_time_roundtrips_with_reminder_eligibility(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    """Acceptance criterion: the reminder opt-in/time round-trips with the
    bot reminder scheduler's eligibility rule (backend.core.reminders).
    """
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=1212)
    headers = {"Authorization": f"tma {init_data}"}

    set_response = await client.patch(
        "/api/me/settings", json={"reminder_time": "08:00"}, headers=headers
    )
    assert set_response.status_code == 200

    result = await db_session.execute(select(User).where(User.tg_user_id == 1212))
    user = result.scalar_one()
    now_berlin = datetime(2026, 7, 12, 8, 0, tzinfo=ZoneInfo("Europe/Berlin"))

    due = await due_for_reminder(db_session, now_berlin)
    assert user.id in {u.id for u in due}

    off_response = await client.patch(
        "/api/me/settings", json={"reminder_time": None}, headers=headers
    )
    assert off_response.status_code == 200

    due_after_off = await due_for_reminder(db_session, now_berlin)
    assert user.id not in {u.id for u in due_after_off}


# --- auto-mark settings (issue #32) --------------------------------------------


async def test_patch_settings_round_trips_auto_mark_booleans(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=1313)
    headers = {"Authorization": f"tma {init_data}"}

    response = await client.patch(
        "/api/me/settings",
        json={"auto_mark_wrong": False, "auto_unmark_correct": False},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["auto_mark_wrong"] is False
    assert body["auto_unmark_correct"] is False

    get_response = await client.get("/api/me/settings", headers=headers)
    assert get_response.json()["auto_mark_wrong"] is False
    assert get_response.json()["auto_unmark_correct"] is False


async def test_patch_settings_rejects_non_boolean_auto_mark_wrong(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=1314)

    response = await client.patch(
        "/api/me/settings",
        json={"auto_mark_wrong": "not-a-bool"},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


async def test_patch_settings_rejects_non_boolean_auto_unmark_correct(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=1315)

    response = await client.patch(
        "/api/me/settings",
        json={"auto_unmark_correct": "not-a-bool"},
        headers={"Authorization": f"tma {init_data}"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize("color", ["mint", "graphite"])
async def test_patch_settings_round_trips_bg_color_and_null_resets_to_default(
    app, client, db_session, db_sessionmaker, fake_bot_token, color
):
    _override_session(app, db_sessionmaker)
    headers = {"Authorization": f"tma {build_init_data(user_id=555)}"}

    patched = await client.patch("/api/me/settings", json={"bg_color": color}, headers=headers)
    assert patched.json()["bg_color"] == color
    fetched = await client.get("/api/me/settings", headers=headers)
    assert fetched.json()["bg_color"] == color

    reset = await client.patch("/api/me/settings", json={"bg_color": None}, headers=headers)
    assert reset.status_code == 200
    assert reset.json()["bg_color"] is None


@pytest.mark.parametrize("value", ["teal", "", "MINT", 5])
async def test_patch_settings_rejects_unknown_bg_color(
    app, client, db_session, db_sessionmaker, fake_bot_token, value
):
    _override_session(app, db_sessionmaker)
    headers = {"Authorization": f"tma {build_init_data(user_id=556)}"}

    response = await client.patch("/api/me/settings", json={"bg_color": value}, headers=headers)

    assert response.status_code == 422
    unchanged = await client.get("/api/me/settings", headers=headers)
    assert unchanged.json()["bg_color"] is None
