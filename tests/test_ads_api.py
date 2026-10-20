"""Ad slots over HTTP: the public image route and the dashboard ad field."""

from __future__ import annotations

import pytest

from backend.core import ads
from backend.core.db import get_session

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
