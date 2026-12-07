from datetime import UTC, datetime
from types import SimpleNamespace

from app.models.camera import Camera
from app.models.camera_permission import CameraPermission
from app.models.incident import Incident
from app.models.notification import Notification
from app.models.recording import Recording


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


def add_camera(db, user, name):
    camera = Camera(
        name=name,
        location="Inventory Room",
        description="Dashboard test camera",
        stream_type="rtsp",
        stream_url=f"rtsp://localhost:8554/{name.lower().replace(' ', '-')}",
        created_by=user.id,
        is_active=True,
    )
    db.add(camera)
    db.flush()
    return camera


def test_dashboard_requires_authentication(test_environment):
    response = test_environment["client"].get("/api/dashboard/summary")
    assert response.status_code == 401


def test_dashboard_returns_database_backed_summary_and_scopes_operator_data(
    test_environment,
    monkeypatch,
):
    users = test_environment["users"]
    now = datetime.now(UTC)

    with test_environment["session_factory"]() as db:
        assigned_camera = add_camera(db, users["main_admin"], "Assigned Camera")
        other_camera = add_camera(db, users["main_admin"], "Other Camera")
        db.add(
            CameraPermission(
                camera_id=assigned_camera.id,
                user_id=users["operator"].id,
            )
        )
        db.add_all(
            [
                Recording(
                    camera_id=assigned_camera.id,
                    camera_name_snapshot=assigned_camera.name,
                    file_name="assigned.mp4",
                    file_path="/tmp/assigned.mp4",
                    status="completed",
                    started_at=now,
                    duration_seconds=30,
                    file_size_bytes=100,
                ),
                Recording(
                    camera_id=other_camera.id,
                    camera_name_snapshot=other_camera.name,
                    file_name="other.mp4",
                    file_path="/tmp/other.mp4",
                    status="completed",
                    started_at=now,
                    duration_seconds=30,
                    file_size_bytes=100,
                ),
                Incident(
                    incident_type="storage",
                    camera_id=assigned_camera.id,
                    camera_name_snapshot=assigned_camera.name,
                    status="active",
                    active_key="storage:assigned",
                    details={},
                ),
                Incident(
                    incident_type="storage",
                    camera_id=other_camera.id,
                    camera_name_snapshot=other_camera.name,
                    status="active",
                    active_key="storage:other",
                    details={},
                ),
                Notification(
                    user_id=users["operator"].id,
                    notification_type="test",
                    title="Operator alert",
                    message="Assigned camera alert",
                    is_read=False,
                ),
            ]
        )
        db.commit()

    monkeypatch.setattr(
        "app.api.v1.dashboard.camera_monitor.get_all_statuses",
        lambda cameras: [
            {
                "camera_id": str(camera.id),
                "status": "online",
            }
            for camera in cameras
        ],
    )
    monkeypatch.setattr(
        "app.api.v1.dashboard.recording_manager.active_recordings",
        lambda: [],
    )
    monkeypatch.setattr(
        "app.api.v1.dashboard.get_storage_status",
        lambda: {
            "maximum_bytes": 1000,
            "used_bytes": 250,
            "available_bytes": 750,
            "usage_percent": 25,
            "can_record": True,
            "retention_days": 14,
        },
    )

    client = test_environment["client"]
    login_as(client, users["operator"])

    response = client.get("/api/dashboard/summary")

    assert response.status_code == 200
    data = response.json()
    assert data["cameras"]["total"] == 1
    assert data["cameras"]["online"] == 1
    assert data["recordings"]["total"] == 1
    assert data["recordings"]["completed_last_24_hours"] == 1
    assert data["incidents"]["active"] == 1
    assert len(data["recent_recordings"]) == 1
    assert len(data["recent_incidents"]) == 1
    assert data["notifications"]["unread"] == 1
    assert data["storage"]["usage_percent"] == 25
    assert data["generated_at"] is not None


def test_dashboard_manager_sees_all_camera_incident_and_recording_counts(
    test_environment,
    monkeypatch,
):
    users = test_environment["users"]
    now = datetime.now(UTC)

    with test_environment["session_factory"]() as db:
        first = add_camera(db, users["main_admin"], "First Camera")
        second = add_camera(db, users["main_admin"], "Second Camera")
        for camera in (first, second):
            db.add(
                Recording(
                    camera_id=camera.id,
                    camera_name_snapshot=camera.name,
                    file_name=f"{camera.name}.mp4",
                    file_path=f"/tmp/{camera.name}.mp4",
                    status="completed",
                    started_at=now,
                    duration_seconds=10,
                    file_size_bytes=10,
                )
            )
            db.add(
                Incident(
                    incident_type="storage",
                    camera_id=camera.id,
                    camera_name_snapshot=camera.name,
                    status="active",
                    active_key=f"storage:{camera.id}",
                    details={},
                )
            )
        db.commit()

    monkeypatch.setattr(
        "app.api.v1.dashboard.camera_monitor.get_all_statuses",
        lambda cameras: [{"status": "unknown"} for _ in cameras],
    )
    monkeypatch.setattr(
        "app.api.v1.dashboard.recording_manager.active_recordings",
        lambda: [],
    )
    monkeypatch.setattr(
        "app.api.v1.dashboard.get_storage_status",
        lambda: {
            "maximum_bytes": 1000,
            "used_bytes": 0,
            "available_bytes": 1000,
            "usage_percent": 0,
            "can_record": True,
            "retention_days": 14,
        },
    )

    client = test_environment["client"]
    login_as(client, users["admin"])

    response = client.get("/api/dashboard/summary")

    assert response.status_code == 200
    assert response.json()["cameras"]["total"] == 2
    assert response.json()["recordings"]["total"] == 2
    assert response.json()["incidents"]["active"] == 2
    assert len(response.json()["recent_recordings"]) == 2
    assert len(response.json()["recent_incidents"]) == 2


def test_system_settings_requires_authentication(test_environment):
    response = test_environment["client"].get("/api/system/settings")
    assert response.status_code == 401


def test_system_settings_is_manager_only_and_excludes_secrets(
    test_environment,
    monkeypatch,
):
    settings = SimpleNamespace(
        app_name="EyeSecure",
        app_env="test",
        session_max_age=28800,
        session_cookie_secure=True,
        session_cookie_samesite="lax",
        max_storage_gb=100,
        storage_reserve_gb=5,
        recording_retention_days=30,
        smtp_host="smtp.example.com",
        smtp_from_email="noreply@example.com",
        ai_indexing_enabled=True,
        clip_model_id="openai/clip-vit-base-patch32",
        ai_frame_interval_seconds=10,
        ai_max_frames_per_recording=500,
        ai_max_upload_mb=10,
        object_detection_enabled=True,
        yolo_model_path="yolov8n.pt",
        object_detection_confidence=0.35,
        object_detection_frame_interval_seconds=5,
        object_detection_max_frames=500,
        smtp_password="must-not-be-returned",
        app_secret_key="must-not-be-returned",
    )
    monkeypatch.setattr("app.api.v1.system_settings.get_settings", lambda: settings)

    client = test_environment["client"]
    csrf_token = login_as(client, test_environment["users"]["operator"])
    forbidden = client.get("/api/system/settings")
    assert forbidden.status_code == 403

    client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_token})
    login_as(client, test_environment["users"]["admin"])
    response = client.get("/api/system/settings")

    assert response.status_code == 200
    data = response.json()
    assert data["storage"]["retention_days"] == 14
    assert data["email"]["delivery_configured"] is True
    assert data["management"]["editable_in_app"] is False
    assert "smtp_password" not in str(data)
    assert "app_secret_key" not in str(data)
