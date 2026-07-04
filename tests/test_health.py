from backend.core.db import check_db_connection


async def test_healthz_returns_200_when_db_reachable(app, client):
    app.dependency_overrides[check_db_connection] = lambda: True

    response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


async def test_healthz_returns_503_when_db_unreachable(app, client):
    app.dependency_overrides[check_db_connection] = lambda: False

    response = await client.get("/healthz")

    assert response.status_code == 503
    assert response.json()["status"] == "error"
