def login_as(client, user):
    csrf_response = client.get("/api/auth/csrf")
    assert csrf_response.status_code == 200
    token = csrf_response.json()["csrf_token"]
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={"email": user.email, "password": "TestPassword123!"},
    )
    assert response.status_code == 200
    return token


def test_storage_status_requires_authentication(test_environment):
    response = test_environment["client"].get("/api/storage/status")
    assert response.status_code == 401


def test_storage_status_does_not_expose_server_path(test_environment, monkeypatch):
    monkeypatch.setattr(
        "app.api.v1.storage.get_storage_status",
        lambda _db=None: {
            "storage_path": "/private/server/storage",
            "maximum_bytes": 1000,
            "used_bytes": 100,
            "available_bytes": 900,
            "usage_percent": 10,
        },
    )
    client = test_environment["client"]
    login_as(client, test_environment["users"]["operator"])

    response = client.get("/api/storage/status")

    assert response.status_code == 200
    assert "storage_path" not in response.json()
    assert response.json()["usage_percent"] == 10


def test_storage_cleanup_requires_admin_role(test_environment, monkeypatch):
    called = []
    monkeypatch.setattr(
        "app.api.v1.storage.cleanup_expired_recordings",
        lambda _db: called.append(True) or {"deleted_count": 0},
    )
    client = test_environment["client"]
    token = login_as(client, test_environment["users"]["operator"])

    response = client.post(
        "/api/storage/cleanup",
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 403
    assert called == []


def test_admin_can_trigger_storage_cleanup(test_environment, monkeypatch):
    expected = {
        "deleted_count": 2,
        "deleted_bytes": 2048,
        "failed_count": 0,
        "retention_days": 14,
    }
    monkeypatch.setattr(
        "app.api.v1.storage.cleanup_expired_recordings",
        lambda _db: expected,
    )
    client = test_environment["client"]
    token = login_as(client, test_environment["users"]["admin"])

    response = client.post(
        "/api/storage/cleanup",
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 200
    assert response.json() == expected


def test_storage_cleanup_requires_csrf(test_environment):
    client = test_environment["client"]
    login_as(client, test_environment["users"]["admin"])

    response = client.post("/api/storage/cleanup")

    assert response.status_code == 403
