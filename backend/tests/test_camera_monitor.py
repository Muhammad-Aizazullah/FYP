import app.workers.camera_monitor as camera_monitor_module
from app.models.camera import Camera
from app.workers.camera_monitor import CameraMonitor


def create_camera(test_environment):
    with test_environment["session_factory"]() as db:
        camera = Camera(
            name="Health Test Camera",
            location="Lab",
            description="Camera health test",
            stream_type="rtsp",
            stream_url="rtsp://127.0.0.1:8554/test",
            is_active=True,
            created_by=test_environment["users"]["admin"].id,
        )

        db.add(camera)
        db.commit()
        db.refresh(camera)

        return camera.id


def test_camera_monitor_marks_camera_online(test_environment):
    camera_id = create_camera(test_environment)

    monitor = CameraMonitor(
        session_factory=test_environment["session_factory"],
        probe=lambda _url: {
            "available": True,
            "streams": [{"codec_type": "video"}],
        },
    )

    monitor.check_once()

    status = monitor.get_status(camera_id)

    assert status["status"] == "online"
    assert status["available"] is True
    assert status["stream_count"] == 1


def test_camera_monitor_requires_two_failures_before_offline(
    test_environment,
    monkeypatch,
):
    camera_id = create_camera(test_environment)

    monitor = CameraMonitor(
        session_factory=test_environment["session_factory"],
        probe=lambda _url: {
            "available": False,
            "streams": [],
        },
        failure_threshold=2,
    )

    stopped = []

    monkeypatch.setattr(
        camera_monitor_module.recording_manager,
        "is_recording",
        lambda _camera_id: True,
    )

    monkeypatch.setattr(
        camera_monitor_module.recording_manager,
        "stop",
        lambda value: stopped.append(value) or True,
    )

    monitor.check_once()

    assert monitor.get_status(camera_id)["status"] == "degraded"
    assert stopped == []

    monitor.check_once()

    assert monitor.get_status(camera_id)["status"] == "offline"
    assert stopped == [camera_id]



def test_camera_monitor_does_not_restore_deleted_camera_state(
    test_environment,
):
    from app.models.camera import Camera
    from app.workers.camera_monitor import CameraMonitor
    from uuid import uuid4

    with test_environment["session_factory"]() as db:
        camera = Camera(
            name="Deleted Camera",
            location="Test Room",
            description="Test",
            stream_type="rtsp",
            stream_url="rtsp://camera.local/stream",
            is_active=True,
            created_by=uuid4(),
        )
        db.add(camera)
        db.commit()
        camera_id = camera.id

    monitor = CameraMonitor(
        session_factory=test_environment["session_factory"],
        probe=lambda _: {"available": True, "streams": [{"codec_type": "video"}]},
    )
    monitor.clear_camera(camera_id)
    monitor.check_once()

    assert monitor.get_status(camera_id)["status"] == "unknown"
