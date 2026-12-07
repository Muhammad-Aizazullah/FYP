from datetime import UTC, datetime
from types import SimpleNamespace

from app.models.recording import Recording
from app.services import storage_service


def login(client, email):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200

    csrf_token = response.json()["csrf_token"]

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


def create_recording(test_environment, file_path):
    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=None,
            camera_name_snapshot="Test Camera",
            file_name=file_path.name,
            file_path=str(file_path),
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=60,
            file_size_bytes=file_path.stat().st_size,
        )
        db.add(recording)
        db.commit()
        db.refresh(recording)
        return recording.id


def configure_storage(monkeypatch, tmp_path):
    settings = SimpleNamespace(storage_path=str(tmp_path))
    monkeypatch.setattr(
        storage_service,
        "get_settings",
        lambda: settings,
    )


def test_admin_can_download_recording(
    test_environment,
    tmp_path,
    monkeypatch,
):
    configure_storage(monkeypatch, tmp_path)

    file_path = tmp_path / "test.mp4"
    file_path.write_bytes(b"test video content")

    recording_id = create_recording(test_environment, file_path)
    client = test_environment["client"]
    login(client, "admin@example.com")

    response = client.get(f"/api/recordings/{recording_id}/download")

    assert response.status_code == 200
    assert response.content == b"test video content"


def test_admin_can_delete_recording(
    test_environment,
    tmp_path,
    monkeypatch,
):
    configure_storage(monkeypatch, tmp_path)

    file_path = tmp_path / "test.mp4"
    file_path.write_bytes(b"test video content")

    recording_id = create_recording(test_environment, file_path)
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")

    response = client.request(
        "DELETE",
        f"/api/recordings/{recording_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={"current_password": "TestPassword123!"},
    )

    assert response.status_code == 200
    assert file_path.exists() is False

    with test_environment["session_factory"]() as db:
        assert db.get(Recording, recording_id) is None


def test_admin_cannot_delete_with_wrong_password(
    test_environment,
    tmp_path,
    monkeypatch,
):
    configure_storage(monkeypatch, tmp_path)

    file_path = tmp_path / "test.mp4"
    file_path.write_bytes(b"test video content")

    recording_id = create_recording(test_environment, file_path)
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")

    response = client.request(
        "DELETE",
        f"/api/recordings/{recording_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={"current_password": "WrongPassword123!"},
    )

    assert response.status_code == 401
    assert file_path.exists() is True


def test_operator_cannot_delete_recording(
    test_environment,
    tmp_path,
    monkeypatch,
):
    configure_storage(monkeypatch, tmp_path)

    file_path = tmp_path / "test.mp4"
    file_path.write_bytes(b"test video content")

    recording_id = create_recording(test_environment, file_path)
    client = test_environment["client"]
    csrf_token = login(client, "operator@example.com")

    response = client.request(
        "DELETE",
        f"/api/recordings/{recording_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={"current_password": "TestPassword123!"},
    )

    assert response.status_code == 403
    assert file_path.exists() is True


def test_admin_can_play_recording_with_http_range(
    test_environment,
    tmp_path,
    monkeypatch,
):
    configure_storage(monkeypatch, tmp_path)

    file_path = tmp_path / "range-test.mp4"
    file_path.write_bytes(b"0123456789")

    recording_id = create_recording(test_environment, file_path)
    client = test_environment["client"]
    login(client, "admin@example.com")

    response = client.get(
        f"/api/recordings/{recording_id}/playback",
        headers={"Range": "bytes=2-5"},
    )

    assert response.status_code == 206
    assert response.content == b"2345"
    assert response.headers["content-range"] == "bytes 2-5/10"
    assert response.headers["accept-ranges"] == "bytes"


def test_admin_can_remove_recording_metadata_when_media_file_is_missing(
    test_environment,
    tmp_path,
    monkeypatch,
):
    configure_storage(monkeypatch, tmp_path)

    missing_file = tmp_path / "missing.mp4"
    recording_id = create_recording_for_missing_file(test_environment, missing_file)
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")

    response = client.request(
        "DELETE",
        f"/api/recordings/{recording_id}",
        headers={"X-CSRF-Token": csrf_token},
        json={"current_password": "TestPassword123!"},
    )

    assert response.status_code == 200
    assert response.json()["file_removed"] is False

    with test_environment["session_factory"]() as db:
        assert db.get(Recording, recording_id) is None


def create_recording_for_missing_file(test_environment, file_path):
    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=None,
            camera_name_snapshot="Missing Media Camera",
            file_name=file_path.name,
            file_path=str(file_path),
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=60,
            file_size_bytes=100,
        )
        db.add(recording)
        db.commit()
        db.refresh(recording)
        return recording.id
