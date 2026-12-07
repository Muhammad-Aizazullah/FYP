import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

from app.models.recording import Recording
from app.services import storage_service

from app.models.camera_permission import CameraPermission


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


def test_manager_can_delete_camera_and_preserve_recordings(
    test_environment,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        storage_service,
        "get_settings",
        lambda: SimpleNamespace(storage_path=str(tmp_path)),
    )
    media = tmp_path / "retained.mp4"
    media.write_bytes(b"video")
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")
    created = create_camera(client, csrf_token, "Historical Camera")
    camera_id = uuid.UUID(created.json()["id"])

    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=camera_id,
            camera_name_snapshot="Historical Camera",
            camera_location_snapshot="Inventory Room",
            camera_description_snapshot="Main inventory camera",
            file_name=media.name,
            file_path=str(media),
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=5,
            file_size_bytes=5,
        )
        db.add(recording)
        db.commit()
        recording_id = recording.id

    response = client.request(
        "DELETE",
        f"/api/cameras/{camera_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={"preserve_recordings": True},
    )

    assert response.status_code == 200
    assert media.exists()
    with test_environment["session_factory"]() as db:
        saved = db.get(Recording, recording_id)
        assert saved is not None
        assert saved.camera_id is None
        assert saved.camera_name_snapshot == "Historical Camera"
        assert saved.camera_location_snapshot == "Inventory Room"
        assert saved.camera_description_snapshot == "Main inventory camera"


def test_manager_can_delete_camera_and_remove_recordings(
    test_environment,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        storage_service,
        "get_settings",
        lambda: SimpleNamespace(storage_path=str(tmp_path)),
    )
    media = tmp_path / "removed.mp4"
    media.write_bytes(b"video")
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")
    created = create_camera(client, csrf_token, "Temporary Camera")
    camera_id = uuid.UUID(created.json()["id"])

    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=camera_id,
            camera_name_snapshot="Temporary Camera",
            file_name=media.name,
            file_path=str(media),
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=5,
            file_size_bytes=5,
        )
        db.add(recording)
        db.commit()
        recording_id = recording.id

    response = client.request(
        "DELETE",
        f"/api/cameras/{camera_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={"preserve_recordings": False},
    )

    assert response.status_code == 200
    assert not media.exists()
    with test_environment["session_factory"]() as db:
        assert db.get(Recording, recording_id) is None


def test_camera_rejects_stream_type_url_mismatch(test_environment):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")
    payload = camera_payload()
    payload["stream_url"] = "http://192.168.1.10/video"

    response = client.post(
        "/api/cameras",
        headers={"X-CSRF-Token": csrf_token},
        json=payload,
    )

    assert response.status_code == 422

