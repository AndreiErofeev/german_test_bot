"""GET /images/<file> (issue #11, part A): serves content/images over HTTP
so the Mini App can render question images without going through the bot's
FSInputFile path. No auth - question images aren't sensitive.
"""

from __future__ import annotations

from httpx import ASGITransport, AsyncClient


async def test_images_route_serves_a_real_catalog_image(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/images/general_021.png")

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert len(response.content) > 0


async def test_images_route_404s_for_a_missing_file(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/images/does-not-exist.png")

    assert response.status_code == 404
