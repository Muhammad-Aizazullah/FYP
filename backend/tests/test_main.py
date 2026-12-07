from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint(tmp_path, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "FRONTEND_DIST", tmp_path / "no-build")
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["application"] == "EyeSecure"


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_root_serves_built_frontend_when_available(tmp_path, monkeypatch):
    from app import main

    distribution = tmp_path / "dist"
    distribution.mkdir()
    (distribution / "index.html").write_text(
        "<!doctype html><title>EyeSecure UI</title>",
        encoding="utf-8",
    )
    monkeypatch.setattr(main, "FRONTEND_DIST", distribution)

    response = client.get("/")

    assert response.status_code == 200
    assert "EyeSecure UI" in response.text
    assert "text/html" in response.headers["content-type"]


def test_spa_routes_fall_back_to_frontend_index(tmp_path, monkeypatch):
    from app import main

    distribution = tmp_path / "dist"
    distribution.mkdir()
    (distribution / "index.html").write_text(
        "<!doctype html><title>EyeSecure UI</title>",
        encoding="utf-8",
    )
    monkeypatch.setattr(main, "FRONTEND_DIST", distribution)

    response = client.get("/reset-password?token=test-token")

    assert response.status_code == 200
    assert "EyeSecure UI" in response.text


def test_unknown_api_routes_do_not_fall_back_to_frontend(tmp_path, monkeypatch):
    from app import main

    distribution = tmp_path / "dist"
    distribution.mkdir()
    (distribution / "index.html").write_text(
        "<!doctype html><title>EyeSecure UI</title>",
        encoding="utf-8",
    )
    monkeypatch.setattr(main, "FRONTEND_DIST", distribution)

    response = client.get("/api/not-a-real-endpoint")

    assert response.status_code == 404
    assert "EyeSecure UI" not in response.text
