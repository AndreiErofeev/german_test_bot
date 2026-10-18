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


async def test_version_returns_the_baked_revision(client, tmp_path, monkeypatch):
    (tmp_path / "REVISION").write_text("2aa0345abc\n")
    monkeypatch.chdir(tmp_path)

    response = await client.get("/version")

    assert response.status_code == 200
    assert response.json() == {"revision": "2aa0345abc"}


async def test_version_is_unknown_without_a_revision_file(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    response = await client.get("/version")

    assert response.status_code == 200
    assert response.json() == {"revision": "unknown"}
