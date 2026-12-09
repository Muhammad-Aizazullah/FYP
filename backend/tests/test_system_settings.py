from app.api.v1 import system_settings
from app.core.config import get_settings
from app.models.system_setting import SystemSetting


def login(client, email):
    csrf_response = client.get("/api/auth/csrf")
    token = csrf_response.json()["csrf_token"]
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={"email": email, "password": "TestPassword123!"},
    )
    assert response.status_code == 200
    return token


def test_main_admin_can_read_effective_system_settings(test_environment):
    client = test_environment["client"]
    login(client, "mainadmin@example.com")

    response = client.get("/api/system/settings")

    assert response.status_code == 200
    assert response.json()["permissions"]["can_edit_storage_policy"] is True
    assert response.json()["storage"]["maximum_gb"] == get_settings().max_storage_gb


def test_main_admin_can_update_storage_policy(test_environment, monkeypatch):
    client = test_environment["client"]
    token = login(client, "mainadmin@example.com")
    monkeypatch.setattr(
        system_settings,
        "get_storage_status",
        lambda _db: {"physical_free_bytes": 100 * 1024**3},
    )

    response = client.put(
        "/api/system/settings/storage-policy",
        headers={"X-CSRF-Token": token},
        json={"maximum_gb": 12, "reserve_gb": 2, "retention_days": 7},
    )

    assert response.status_code == 200
    assert response.json()["storage"] == {
        "maximum_gb": 12,
        "reserve_gb": 2,
        "retention_days": 7,
    }

    with test_environment["session_factory"]() as db:
        setting = db.get(SystemSetting, "storage_policy")
        assert setting is not None
        assert setting.value["retention_days"] == 7


def test_admin_cannot_update_global_storage_policy(test_environment):
    client = test_environment["client"]
    token = login(client, "admin@example.com")

    response = client.put(
        "/api/system/settings/storage-policy",
        headers={"X-CSRF-Token": token},
        json={"maximum_gb": 12, "reserve_gb": 2, "retention_days": 7},
    )

    assert response.status_code == 403


def test_storage_policy_rejects_reserve_equal_to_limit(test_environment):
    client = test_environment["client"]
    token = login(client, "mainadmin@example.com")

    response = client.put(
        "/api/system/settings/storage-policy",
        headers={"X-CSRF-Token": token},
        json={"maximum_gb": 10, "reserve_gb": 10, "retention_days": 7},
    )

    assert response.status_code == 422


def test_operator_cannot_read_system_settings(test_environment):
    client = test_environment["client"]
    login(client, "operator@example.com")

    response = client.get("/api/system/settings")

    assert response.status_code == 403


def test_saved_storage_policy_is_used_by_storage_status(test_environment, monkeypatch):
    client = test_environment["client"]
    token = login(client, "mainadmin@example.com")
    monkeypatch.setattr(
        system_settings,
        "get_storage_status",
        lambda _db: {"physical_free_bytes": 100 * 1024**3},
    )

    update = client.put(
        "/api/system/settings/storage-policy",
        headers={"X-CSRF-Token": token},
        json={"maximum_gb": 12, "reserve_gb": 2, "retention_days": 7},
    )
    assert update.status_code == 200

    response = client.get("/api/storage/status")

    assert response.status_code == 200
    assert response.json()["maximum_bytes"] == 12 * 1024**3
    assert response.json()["reserve_bytes"] == 2 * 1024**3
    assert response.json()["retention_days"] == 7



def test_storage_policy_preserves_fractional_gigabytes(test_environment):
    client = test_environment["client"]
    token = login(client, "mainadmin@example.com")

    response = client.put(
        "/api/system/settings/storage-policy",
        headers={"X-CSRF-Token": token},
        json={"maximum_gb": 0.5, "reserve_gb": 0.125, "retention_days": 7},
    )

    assert response.status_code == 200
    assert response.json()["storage"]["maximum_gb"] == 0.5
    assert response.json()["storage"]["reserve_gb"] == 0.125

    status = client.get("/api/storage/status")
    assert status.status_code == 200
    assert status.json()["maximum_bytes"] == 512 * 1024**2
    assert status.json()["reserve_bytes"] == 128 * 1024**2
