import uuid
from datetime import UTC, datetime

from app.models.camera import Camera
from app.models.camera_permission import CameraPermission
from app.models.detection_event import DetectionEvent
from app.models.recording import Recording


def login_as(client, user):
    token = client.get("/api/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={"email": user.email, "password": "TestPassword123!"},
    )
    assert response.status_code == 200
    return token


def add_camera(db, user, name):
    camera = Camera(
        name=name,
        stream_type="rtsp",
        stream_url=f"rtsp://127.0.0.1/{uuid.uuid4()}",
        created_by=user.id,
    )
    db.add(camera)
    db.flush()
    return camera


def add_detection(db, camera, name):
    recording = Recording(
        camera_id=camera.id,
        camera_name_snapshot=name,
        file_name=f"{uuid.uuid4()}.mp4",
        file_path=f"/tmp/{uuid.uuid4()}.mp4",
        status="completed",
        started_at=datetime.now(UTC),
        duration_seconds=60,
        file_size_bytes=100,
        detection_status="completed",
        detection_attempts=1,
    )
    db.add(recording)
    db.flush()
    event = DetectionEvent(
        recording_id=recording.id,
        camera_id=camera.id,
        camera_name_snapshot=name,
        detected_at=datetime.now(UTC),
        timestamp_seconds=5.0,
        class_id=0,
        class_name="person",
        confidence=0.95,
        track_id=10,
        bounding_box={"x1": 1, "y1": 2, "x2": 20, "y2": 30},
    )
    db.add(event)
    db.flush()
    return recording, event


def test_detection_status_requires_authentication(test_environment):
    response = test_environment["client"].get("/api/detections/status")

    assert response.status_code == 401


def test_operator_only_sees_detection_events_for_assigned_cameras(test_environment):
    users = test_environment["users"]
    with test_environment["session_factory"]() as db:
        allowed = add_camera(db, users["admin"], "Assigned Camera")
        restricted = add_camera(db, users["admin"], "Restricted Camera")
        db.add(
            CameraPermission(
                camera_id=allowed.id,
                user_id=users["operator"].id,
            )
        )
        _, allowed_event = add_detection(db, allowed, allowed.name)
        add_detection(db, restricted, restricted.name)
        db.commit()

    client = test_environment["client"]
    login_as(client, users["operator"])
    response = client.get("/api/detections")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == str(allowed_event.id)
    assert data[0]["class_name"] == "person"


def test_detection_class_filter_returns_matching_events(test_environment):
    users = test_environment["users"]
    with test_environment["session_factory"]() as db:
        camera = add_camera(db, users["admin"], "Class Filter Camera")
        _, event = add_detection(db, camera, camera.name)
        db.commit()

    client = test_environment["client"]
    login_as(client, users["admin"])
    response = client.get("/api/detections?class_name=PERSON")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [str(event.id)]


def test_only_managers_can_request_detection_reindex(test_environment, monkeypatch):
    users = test_environment["users"]
    with test_environment["session_factory"]() as db:
        camera = add_camera(db, users["admin"], "Reindex Camera")
        recording, _ = add_detection(db, camera, camera.name)
        recording.detection_status = "failed"
        db.commit()
        recording_id = recording.id

    client = test_environment["client"]
    csrf = login_as(client, users["operator"])
    monkeypatch.setattr(
        "app.api.v1.detections.get_settings",
        lambda: type("Settings", (), {"object_detection_enabled": True})(),
    )

    response = client.post(
        f"/api/detections/reindex/{recording_id}",
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 403
