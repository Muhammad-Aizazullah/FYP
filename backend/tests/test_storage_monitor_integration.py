from importlib import import_module

from sqlalchemy import select

from app.models.camera import Camera
from app.models.camera_permission import CameraPermission
from app.models.incident import Incident
from app.models.notification import Notification

storage_monitor_module = import_module("app.workers.storage_monitor")


def create_camera(db, user):
    camera = Camera(
        name="Storage Test Camera",
        location="Inventory Room",
        description="Storage monitor integration test",
        stream_type="rtsp",
        stream_url="rtsp://localhost:8554/test",
        created_by=user.id,
        is_active=True,
    )
    db.add(camera)
    db.commit()
    db.refresh(camera)
    return camera


def assign_operator(db, camera, operator):
    permission = CameraPermission(
        camera_id=camera.id,
        user_id=operator.id,
    )
    db.add(permission)
    db.commit()


def get_database_state(session_factory, camera_id):
    with session_factory() as db:
        incidents = db.scalars(select(Incident).where(Incident.camera_id == camera_id)).all()
        notifications = db.scalars(select(Notification)).all()

        return incidents, notifications


def test_storage_monitor_creates_incident_and_notifies_recipients(
    test_environment,
    monkeypatch,
):
    session_factory = test_environment["session_factory"]
    users = test_environment["users"]

    with session_factory() as db:
        camera = create_camera(db, users["main_admin"])
        assign_operator(db, camera, users["operator"])
        camera_id = camera.id

    monitor = storage_monitor_module.StorageMonitor()
    monitor.configure(session_factory)

    monkeypatch.setattr(
        storage_monitor_module,
        "get_storage_status",
        lambda: {"available_bytes": 1024},
    )
    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "active_recordings",
        lambda: [{"camera_id": str(camera_id)}],
    )
    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "stop",
        lambda requested_camera_id: requested_camera_id == camera_id,
    )

    result = monitor.check_once()

    assert result["storage_safe"] is False
    assert result["stopped_recordings"] == 1
    assert result["incidents_created"] == 1

    incidents, notifications = get_database_state(
        session_factory,
        camera_id,
    )

    assert len(incidents) == 1
    assert incidents[0].status == "active"
    assert incidents[0].active_key == f"storage:{camera_id}"

    recipient_ids = {item.user_id for item in notifications}

    assert recipient_ids == {
        users["main_admin"].id,
        users["admin"].id,
        users["operator"].id,
    }


def test_storage_monitor_does_not_create_duplicate_incidents(
    test_environment,
    monkeypatch,
):
    session_factory = test_environment["session_factory"]
    users = test_environment["users"]

    with session_factory() as db:
        camera = create_camera(db, users["main_admin"])
        camera_id = camera.id

    monitor = storage_monitor_module.StorageMonitor()
    monitor.configure(session_factory)

    monkeypatch.setattr(
        storage_monitor_module,
        "get_storage_status",
        lambda: {"available_bytes": 1024},
    )

    active_recordings = [
        [{"camera_id": str(camera_id)}],
        [{"camera_id": str(camera_id)}],
    ]

    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "active_recordings",
        lambda: active_recordings.pop(0),
    )
    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "stop",
        lambda requested_camera_id: True,
    )

    first_result = monitor.check_once()
    second_result = monitor.check_once()

    incidents, notifications = get_database_state(
        session_factory,
        camera_id,
    )

    assert first_result["incidents_created"] == 1
    assert second_result["incidents_created"] == 0
    assert len(incidents) == 1
    assert len(notifications) == 2


def test_storage_monitor_resolves_incident_after_recovery(
    test_environment,
    monkeypatch,
):
    session_factory = test_environment["session_factory"]
    users = test_environment["users"]

    with session_factory() as db:
        camera = create_camera(db, users["main_admin"])
        assign_operator(db, camera, users["operator"])
        camera_id = camera.id

    monitor = storage_monitor_module.StorageMonitor()
    monitor.configure(session_factory)

    monkeypatch.setattr(
        storage_monitor_module,
        "get_storage_status",
        lambda: {"available_bytes": 1024},
    )
    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "active_recordings",
        lambda: [{"camera_id": str(camera_id)}],
    )
    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "stop",
        lambda requested_camera_id: True,
    )

    monitor.check_once()

    monkeypatch.setattr(
        storage_monitor_module,
        "get_storage_status",
        lambda: {"available_bytes": 1024 * 1024 * 1024},
    )

    result = monitor.check_once()

    incidents, notifications = get_database_state(
        session_factory,
        camera_id,
    )

    assert result["storage_safe"] is True
    assert result["incidents_resolved"] == 1
    assert len(incidents) == 1
    assert incidents[0].status == "resolved"
    assert incidents[0].active_key is None
    assert incidents[0].resolved_at is not None

    assert len(notifications) == 6

    resolved_notifications = [
        item for item in notifications if item.notification_type == "storage_resolved"
    ]

    assert len(resolved_notifications) == 3

    for notification in resolved_notifications:
        assert "has not been restarted automatically" in notification.message.lower()


def test_storage_monitor_does_not_create_incident_when_stop_fails(
    test_environment,
    monkeypatch,
):
    session_factory = test_environment["session_factory"]
    users = test_environment["users"]

    with session_factory() as db:
        camera = create_camera(db, users["main_admin"])
        camera_id = camera.id

    monitor = storage_monitor_module.StorageMonitor()
    monitor.configure(session_factory)

    monkeypatch.setattr(
        storage_monitor_module,
        "get_storage_status",
        lambda: {"available_bytes": 1024},
    )
    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "active_recordings",
        lambda: [{"camera_id": str(camera_id)}],
    )
    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "stop",
        lambda requested_camera_id: False,
    )

    result = monitor.check_once()

    incidents, notifications = get_database_state(
        session_factory,
        camera_id,
    )

    assert result["stopped_recordings"] == 0
    assert result["incidents_created"] == 0
    assert incidents == []
    assert notifications == []


def test_storage_monitor_does_not_restart_recordings_after_recovery(
    test_environment,
    monkeypatch,
):
    session_factory = test_environment["session_factory"]
    users = test_environment["users"]

    with session_factory() as db:
        camera = create_camera(db, users["main_admin"])
        camera_id = camera.id

    monitor = storage_monitor_module.StorageMonitor()
    monitor.configure(session_factory)

    stop_calls = []

    monkeypatch.setattr(
        storage_monitor_module,
        "get_storage_status",
        lambda: {"available_bytes": 1024},
    )
    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "active_recordings",
        lambda: [{"camera_id": str(camera_id)}],
    )
    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "stop",
        lambda requested_camera_id: stop_calls.append(requested_camera_id) or True,
    )

    monitor.check_once()

    monkeypatch.setattr(
        storage_monitor_module,
        "get_storage_status",
        lambda: {"available_bytes": 1024 * 1024 * 1024},
    )

    monitor.check_once()

    assert stop_calls == [camera_id]
