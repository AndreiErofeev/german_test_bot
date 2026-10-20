"""Ad slots over HTTP: the public image route and the dashboard ad field."""

from __future__ import annotations

import pytest

from backend.core import ads
from backend.core.config import get_settings
from backend.core.db import get_session
from tests.miniapp_init_data import FAKE_BOT_TOKEN, build_init_data

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 32


def _override_session(app, db_sessionmaker):
    async def _override():
        async with db_sessionmaker() as session:
            yield session

    app.dependency_overrides[get_session] = _override


async def _enabled_image_slot(db_session, slot="home_banner", data=PNG):
    await ads.set_image(db_session, slot, data)
    ad = await ads.set_enabled(db_session, slot, True)
    return ad.image_hash


@pytest.mark.parametrize(
    ("data", "content_type"), [(PNG, "image/png"), (WEBP, "image/webp")], ids=["png", "webp"]
)
async def test_image_route_serves_bytes_with_type_and_immutable_cache(
    app, client, db_session, db_sessionmaker, data, content_type
):
    _override_session(app, db_sessionmaker)
    image_hash = await _enabled_image_slot(db_session, data=data)

    response = await client.get(f"/api/ads/home_banner/image/{image_hash}")

    assert response.status_code == 200
    assert response.content == data
    assert response.headers["content-type"] == content_type
    assert response.headers["cache-control"] == "public, max-age=31536000, immutable"


async def test_image_route_404s_for_a_missing_slot_row(app, client, db_sessionmaker, db_session):
    _override_session(app, db_sessionmaker)

    response = await client.get("/api/ads/home_banner/image/" + "0" * 64)

    assert response.status_code == 404


async def test_image_route_404s_for_an_unknown_slot(app, client, db_sessionmaker, db_session):
    _override_session(app, db_sessionmaker)

    response = await client.get("/api/ads/sidebar/image/" + "0" * 64)

    assert response.status_code == 404


async def test_image_route_404s_for_a_disabled_slot(app, client, db_session, db_sessionmaker):
    _override_session(app, db_sessionmaker)
    image_hash = await _enabled_image_slot(db_session)
    await ads.set_enabled(db_session, "home_banner", False)

    response = await client.get(f"/api/ads/home_banner/image/{image_hash}")

    assert response.status_code == 404


async def test_image_route_404s_for_a_slot_with_no_image(app, client, db_session, db_sessionmaker):
    _override_session(app, db_sessionmaker)
    await ads.set_text(db_session, "home_banner", "Text only")
    await ads.set_enabled(db_session, "home_banner", True)

    response = await client.get("/api/ads/home_banner/image/" + "0" * 64)

    assert response.status_code == 404


async def test_image_route_404s_for_an_old_hash(app, client, db_session, db_sessionmaker):
    _override_session(app, db_sessionmaker)
    old_hash = await _enabled_image_slot(db_session)
    await ads.set_image(db_session, "home_banner", WEBP)

    response = await client.get(f"/api/ads/home_banner/image/{old_hash}")

    assert response.status_code == 404


# --- dashboard ad field ---------------------------------------------------------


@pytest.fixture
def fake_bot_token(monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", FAKE_BOT_TOKEN)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


async def _dashboard(app, client, db_sessionmaker) -> dict:
    _override_session(app, db_sessionmaker)
    init_data = build_init_data(user_id=777000111)
    response = await client.get(
        "/api/me/dashboard", headers={"Authorization": f"tma {init_data}"}
    )
    assert response.status_code == 200
    return response.json()


async def test_dashboard_has_no_ad_field_with_no_rows(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    body = await _dashboard(app, client, db_sessionmaker)

    assert "ads" not in body
    assert "ads_enabled" not in body


async def test_dashboard_has_no_ad_field_when_all_slots_are_disabled(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    for slot in ads.SLOTS:
        await ads.set_text(db_session, slot, f"Ad for {slot}")
        await ads.set_link(db_session, slot, "https://example.com")

    body = await _dashboard(app, client, db_sessionmaker)

    assert "ads" not in body
    assert "Ad for" not in str(body)


async def test_dashboard_has_no_ad_field_when_only_the_bot_slot_is_enabled(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    await ads.set_text(db_session, "exam_result", "Exam ad")
    await ads.set_enabled(db_session, "exam_result", True)

    body = await _dashboard(app, client, db_sessionmaker)

    assert "ads" not in body


async def test_dashboard_sends_only_the_one_enabled_slot(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    await ads.set_text(db_session, "home_banner", "Home ad")
    await ads.set_link(db_session, "home_banner", "https://example.com/home")
    image_hash = await _enabled_image_slot(db_session, "home_banner")
    await ads.set_text(db_session, "practice_banner", "Practice ad (off)")

    body = await _dashboard(app, client, db_sessionmaker)

    assert body["ads"] == {
        "home_banner": {
            "text": "Home ad",
            "link_url": "https://example.com/home",
            "image_url": f"/api/ads/home_banner/image/{image_hash}",
        }
    }


async def test_dashboard_sends_two_enabled_slots_and_not_the_third(
    app, client, db_session, db_sessionmaker, fake_bot_token
):
    await ads.set_text(db_session, "home_banner", "Home ad")
    await ads.set_enabled(db_session, "home_banner", True)
    await ads.set_text(db_session, "practice_banner", "Practice ad")
    await ads.set_enabled(db_session, "practice_banner", True)
    await ads.set_text(db_session, "exam_result", "Exam ad (off)")

    body = await _dashboard(app, client, db_sessionmaker)

    assert body["ads"] == {
        "home_banner": {"text": "Home ad", "link_url": None, "image_url": None},
        "practice_banner": {"text": "Practice ad", "link_url": None, "image_url": None},
    }
