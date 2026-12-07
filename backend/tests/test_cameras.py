import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from app.models.camera import Camera
from app.models.camera_permission import CameraPermission
from app.models.recording import Recording


def login(client, email):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200

    csrf_token = response.json()["csrf_token"]
    _csrf_tokens[id(client)] = csrf_token

    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "email": email,
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 200
    return csrf_token


def camera_payload(name="Inventory Camera"):
    return {
        "name": name,
        "location": "Inventory Room",
        "description": "Main inventory camera",
        "stream_type": "rtsp",
        "stream_url": "rtsp://192.168.1.10:554/stream",
    }


def create_camera(client, csrf_token, name="Inventory Camera"):
    return client.post(
        "/api/cameras",
        headers={"X-CSRF-Token": csrf_token},
        json=camera_payload(name),
    )


def test_main_admin_can_create_camera(test_environment):
    client = test_environment["client"]
    login(client, "mainadmin@example.com")

    response = create_camera(client, get_csrf_token(client))

    assert response.status_code == 201
    assert response.json()["name"] == "Inventory Camera"
    assert "stream_url" not in response.json()


def test_admin_can_create_camera(test_environment):
    client = test_environment["client"]
    login(client, "admin@example.com")

    response = create_camera(client, get_csrf_token(client))

    assert response.status_code == 201


def test_operator_cannot_create_camera(test_environment):
    client = test_environment["client"]
    login(client, "operator@example.com")

    response = create_camera(client, get_csrf_token(client))

    assert response.status_code == 403


def test_unauthenticated_user_cannot_list_cameras(test_environment):
    client = test_environment["client"]

    response = client.get("/api/cameras")

    assert response.status_code == 401


def test_manager_can_list_all_cameras(test_environment):
    client = test_environment["client"]
    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    first = create_camera(client, csrf_token, "Camera One")
    second = create_camera(client, csrf_token, "Camera Two")

    assert first.status_code == 201
    assert second.status_code == 201

    response = client.get("/api/cameras")

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_operator_only_sees_assigned_cameras(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    first = create_camera(client, csrf_token, "Assigned Camera")
    second = create_camera(client, csrf_token, "Unassigned Camera")

    assert first.status_code == 201
    assert second.status_code == 201

    camera_id = uuid.UUID(first.json()["id"])
    operator_id = users["operator"].id

    assignment = client.put(
        f"/api/cameras/{camera_id}/operators",
        headers={"X-CSRF-Token": csrf_token},
        json={"operator_ids": [str(operator_id)]},
    )

    assert assignment.status_code == 200

    client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )

    login(client, "operator@example.com")

    response = client.get("/api/cameras")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["name"] == "Assigned Camera"


def test_operator_cannot_access_unassigned_camera(test_environment):
    client = test_environment["client"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    created = create_camera(client, csrf_token)
    camera_id = created.json()["id"]

    client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )

    login(client, "operator@example.com")

    response = client.get(f"/api/cameras/{camera_id}")

    assert response.status_code == 404


def test_operator_can_access_assigned_camera(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    created = create_camera(client, csrf_token)
    camera_id = uuid.UUID(created.json()["id"])

    assignment = client.put(
        f"/api/cameras/{camera_id}/operators",
        headers={"X-CSRF-Token": csrf_token},
        json={"operator_ids": [str(users["operator"].id)]},
    )

    assert assignment.status_code == 200

    client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )

    login(client, "operator@example.com")

    response = client.get(f"/api/cameras/{camera_id}")

    assert response.status_code == 200
    assert response.json()["id"] == str(camera_id)


def test_manager_can_update_camera(test_environment):
    client = test_environment["client"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    created = create_camera(client, csrf_token)
    camera_id = created.json()["id"]

    response = client.patch(
        f"/api/cameras/{camera_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={"name": "Updated Camera"},
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Camera"


def test_operator_cannot_update_camera(test_environment):
    client = test_environment["client"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    created = create_camera(client, csrf_token)
    camera_id = created.json()["id"]

    client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )

    login(client, "operator@example.com")
    csrf_token = get_csrf_token(client)

    response = client.patch(
        f"/api/cameras/{camera_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={"name": "Unauthorized Update"},
    )

    assert response.status_code == 403


def test_manager_can_assign_operator(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    created = create_camera(client, csrf_token)
    camera_id = uuid.UUID(created.json()["id"])
    operator_id = users["operator"].id

    response = client.put(
        f"/api/cameras/{camera_id}/operators",
        headers={"X-CSRF-Token": csrf_token},
        json={"operator_ids": [str(operator_id)]},
    )

    assert response.status_code == 200
    assert response.json()["operator_ids"] == [str(operator_id)]


def test_manager_cannot_assign_admin_as_operator(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    created = create_camera(client, csrf_token)
    camera_id = created.json()["id"]

    response = client.put(
        f"/api/cameras/{camera_id}/operators",
        headers={"X-CSRF-Token": csrf_token},
        json={"operator_ids": [str(users["admin"].id)]},
    )

    assert response.status_code == 400


def test_duplicate_operator_ids_are_rejected(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    created = create_camera(client, csrf_token)
    camera_id = created.json()["id"]
    operator_id = str(users["operator"].id)

    response = client.put(
        f"/api/cameras/{camera_id}/operators",
        headers={"X-CSRF-Token": csrf_token},
        json={"operator_ids": [operator_id, operator_id]},
    )

    assert response.status_code == 422


def test_operator_cannot_list_camera_operators(test_environment):
    client = test_environment["client"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    created = create_camera(client, csrf_token)
    camera_id = created.json()["id"]

    client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )

    login(client, "operator@example.com")

    response = client.get(f"/api/cameras/{camera_id}/operators")

    assert response.status_code == 403


def test_camera_permissions_are_saved(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    login(client, "admin@example.com")
    csrf_token = get_csrf_token(client)

    created = create_camera(client, csrf_token)
    camera_id = uuid.UUID(created.json()["id"])

    client.put(
        f"/api/cameras/{camera_id}/operators",
        headers={"X-CSRF-Token": csrf_token},
        json={"operator_ids": [str(users["operator"].id)]},
    )

    with test_environment["session_factory"]() as db:
        permission = (
            db.query(CameraPermission)
            .filter_by(
                camera_id=camera_id,
                user_id=users["operator"].id,
            )
            .first()
        )

        assert permission is not None


_csrf_tokens = {}


def get_csrf_token(client):
    return _csrf_tokens[id(client)]



def test_manager_can_delete_camera_and_preserve_recording_history(test_environment):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")
    created = create_camera(client, csrf_token, "Historical Camera")
    camera_id = uuid.UUID(created.json()["id"])

    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=camera_id,
            camera_name_snapshot="Historical Camera",
            camera_location_snapshot="Original Warehouse",
            camera_description_snapshot="Historical camera description",
            file_name="historical.mp4",
            file_path="unused.mp4",
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=30,
            file_size_bytes=100,
        )
        db.add(recording)
        db.commit()
        recording_id = recording.id

    response = client.request(
        "DELETE",
        f"/api/cameras/{camera_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "current_password": "TestPassword123!",
            "preserve_recordings": True,
        },
    )

    assert response.status_code == 200
    assert response.json()["preserved_recordings"] is True

    with test_environment["session_factory"]() as db:
        assert db.get(Camera, camera_id) is None
        preserved = db.get(Recording, recording_id)
        assert preserved is not None
        assert preserved.camera_id is None
        assert preserved.camera_name_snapshot == "Historical Camera"
        assert preserved.camera_location_snapshot == "Original Warehouse"
        assert preserved.camera_description_snapshot == "Historical camera description"


def test_operator_cannot_delete_camera(test_environment):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")
    created = create_camera(client, csrf_token)
    camera_id = created.json()["id"]

    client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_token})
    csrf_token = login(client, "operator@example.com")

    response = client.request(
        "DELETE",
        f"/api/cameras/{camera_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "current_password": "TestPassword123!",
            "preserve_recordings": True,
        },
    )

    assert response.status_code == 403



def test_manager_can_delete_camera_and_recordings(test_environment, tmp_path, monkeypatch):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")
    created = create_camera(client, csrf_token, "Delete Camera")
    camera_id = uuid.UUID(created.json()["id"])

    file_path = tmp_path / "recording.mp4"
    file_path.write_bytes(b"recorded video")

    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=camera_id,
            camera_name_snapshot="Delete Camera",
            file_name=file_path.name,
            file_path=str(file_path),
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=10,
            file_size_bytes=file_path.stat().st_size,
        )
        db.add(recording)
        db.commit()
        recording_id = recording.id

    monkeypatch.setattr(
        "app.api.v1.cameras.validate_storage_file_path",
        lambda _: file_path,
    )

    response = client.request(
        "DELETE",
        f"/api/cameras/{camera_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "current_password": "TestPassword123!",
            "preserve_recordings": False,
        },
    )

    assert response.status_code == 200
    assert response.json()["preserved_recordings"] is False
    assert file_path.exists() is False

    with test_environment["session_factory"]() as db:
        assert db.get(Camera, camera_id) is None
        assert db.get(Recording, recording_id) is None


def test_camera_delete_restores_staged_media_when_commit_fails(
    test_environment,
    tmp_path,
    monkeypatch,
):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")
    created = create_camera(client, csrf_token, "Rollback Camera")
    camera_id = uuid.UUID(created.json()["id"])

    file_path = tmp_path / "rollback-recording.mp4"
    file_path.write_bytes(b"recorded video")

    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=camera_id,
            camera_name_snapshot="Rollback Camera",
            file_name=file_path.name,
            file_path=str(file_path),
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=10,
            file_size_bytes=file_path.stat().st_size,
        )
        db.add(recording)
        db.commit()
        recording_id = recording.id

    monkeypatch.setattr(
        "app.api.v1.cameras.validate_storage_file_path",
        lambda _: file_path,
    )

    def fail_commit(self):
        raise RuntimeError("simulated commit failure")

    monkeypatch.setattr(Session, "commit", fail_commit)

    with pytest.raises(RuntimeError, match="simulated commit failure"):
        client.request(
            "DELETE",
            f"/api/cameras/{camera_id}",
            headers={"X-CSRF-Token": csrf_token},
            json={
                "current_password": "TestPassword123!",
                "preserve_recordings": False,
            },
        )

    assert file_path.exists() is True

    with test_environment["session_factory"]() as db:
        assert db.get(Camera, camera_id) is not None
        assert db.get(Recording, recording_id) is not None
