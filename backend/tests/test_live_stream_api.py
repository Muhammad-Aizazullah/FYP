from pathlib import Path

from app.models.camera import Camera
from app.models.camera_permission import CameraPermission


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


def create_camera(test_environment, assigned_user=None):
    users = test_environment["users"]
    with test_environment["session_factory"]() as db:
        camera = Camera(
            name="Live Test Camera",
            location="Test Lab",
            description="Live stream API test",
            stream_type="rtsp",
            stream_url="rtsp://127.0.0.1:8554/test",
            created_by=users["admin"].id,
        )
        db.add(camera)
        db.flush()
        camera_id = camera.id
        if assigned_user is not None:
            db.add(
                CameraPermission(
                    camera_id=camera_id,
                    user_id=assigned_user.id,
                )
            )
        db.commit()
    return camera_id


def test_live_stream_status_requires_authentication(test_environment):
    camera_id = create_camera(test_environment)

    response = test_environment["client"].get(
        f"/api/cameras/{camera_id}/live/status"
    )

    assert response.status_code == 401


def test_operator_cannot_start_live_stream_for_unassigned_camera(test_environment):
    camera_id = create_camera(test_environment)
    client = test_environment["client"]
    token = login_as(client, test_environment["users"]["operator"])

    response = client.post(
        f"/api/cameras/{camera_id}/live/start",
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 404


def test_start_live_stream_requires_csrf(test_environment, monkeypatch):
    camera_id = create_camera(test_environment)
    client = test_environment["client"]
    login_as(client, test_environment["users"]["admin"])
    monkeypatch.setattr(
        "app.api.v1.live_streams.live_stream_manager.start",
        lambda _camera: {"status": "starting"},
    )

    response = client.post(f"/api/cameras/{camera_id}/live/start")

    assert response.status_code == 403


def test_manager_can_start_and_check_live_stream(test_environment, monkeypatch):
    camera_id = create_camera(test_environment)
    client = test_environment["client"]
    token = login_as(client, test_environment["users"]["admin"])

    monkeypatch.setattr(
        "app.api.v1.live_streams.live_stream_manager.start",
        lambda camera: {
            "camera_id": str(camera.id),
            "status": "starting",
            "started_at": "2026-12-07T00:00:00+00:00",
        },
    )
    monkeypatch.setattr(
        "app.api.v1.live_streams.live_stream_manager.get_status",
        lambda value: {
            "camera_id": str(value),
            "is_live": True,
            "playlist_ready": True,
            "started_at": "2026-12-07T00:00:00+00:00",
        },
    )

    start_response = client.post(
        f"/api/cameras/{camera_id}/live/start",
        headers={"X-CSRF-Token": token},
    )
    status_response = client.get(f"/api/cameras/{camera_id}/live/status")

    assert start_response.status_code == 202
    assert status_response.status_code == 200
    assert status_response.json()["is_live"] is True


def test_live_playlist_is_served_only_for_accessible_camera(
    test_environment,
    tmp_path,
    monkeypatch,
):
    camera_id = create_camera(test_environment)
    playlist = tmp_path / "index.m3u8"
    playlist.write_text("#EXTM3U", encoding="utf-8")
    monkeypatch.setattr(
        "app.api.v1.live_streams.live_stream_manager.get_playlist_path",
        lambda _camera_id: playlist,
    )

    client = test_environment["client"]
    login_as(client, test_environment["users"]["admin"])
    response = client.get(f"/api/cameras/{camera_id}/live/playlist.m3u8")

    assert response.status_code == 200
    assert response.text == "#EXTM3U"
    assert "no-store" in response.headers["cache-control"]


def test_live_segment_rejects_path_traversal(test_environment, monkeypatch):
    camera_id = create_camera(test_environment)
    client = test_environment["client"]
    login_as(client, test_environment["users"]["admin"])
    called = []
    monkeypatch.setattr(
        "app.api.v1.live_streams.live_stream_manager.get_segment_path",
        lambda _camera_id, name: called.append(name),
    )

    response = client.get(
        f"/api/cameras/{camera_id}/live/..%2Findex.m3u8"
    )

    assert response.status_code == 404
    assert called == []
