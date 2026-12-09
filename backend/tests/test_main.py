from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint():
    response = client.get("/")

    assert response.status_code == 200
    if "application/json" in response.headers.get("content-type", ""):
        assert response.json()["application"] == "EyeSecure"
    else:
        assert "text/html" in response.headers.get("content-type", "")
        assert 'id="app"' in response.text


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
