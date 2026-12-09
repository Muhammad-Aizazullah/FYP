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


def test_camera_monitor_marks_camera_online(test_environment, monkeypatch):
    camera_id = create_camera(test_environment)

    monkeypatch.setattr(camera_monitor_module.recording_manager, "is_recording", lambda _id: True)
    monkeypatch.setattr(camera_monitor_module.live_stream_manager, "is_live", lambda _id: True)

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
    with test_environment["session_factory"]() as db:
        camera = Camera(
            name="Deleted Camera",
            location="Test Room",
            description="Test",
            stream_type="rtsp",
            stream_url="rtsp://camera.local/stream",
            is_active=True,
            created_by=test_environment["users"]["admin"].id,
        )
        db.add(camera)
        db.commit()
        camera_id = camera.id
        db.delete(camera)
        db.commit()

    monitor = CameraMonitor(
        session_factory=test_environment["session_factory"],
        probe=lambda _: {"available": True, "streams": [{"codec_type": "video"}]},
    )
    monitor.clear_camera(camera_id)
    monitor.check_once()

    assert monitor.get_status(camera_id)["status"] == "unknown"



def test_camera_monitor_starts_recording_and_live_view_for_online_camera(
    test_environment,
    monkeypatch,
):
    camera_id = create_camera(test_environment)
    started = []

    monkeypatch.setattr(
        camera_monitor_module.recording_manager,
        "is_recording",
        lambda _camera_id: False,
    )
    monkeypatch.setattr(
        camera_monitor_module.recording_manager,
        "start",
        lambda camera: started.append(("recording", camera.id)),
    )
    monkeypatch.setattr(
        camera_monitor_module.live_stream_manager,
        "is_live",
        lambda _camera_id: False,
    )
    monkeypatch.setattr(
        camera_monitor_module.live_stream_manager,
        "start",
        lambda camera: started.append(("live", camera.id)),
    )

    monitor = CameraMonitor(
        session_factory=test_environment["session_factory"],
        probe=lambda _url: {
            "available": True,
            "streams": [{"codec_type": "video"}],
        },
    )
    monitor.check_once()

    assert ("recording", camera_id) in started
    assert ("live", camera_id) in started
    assert monitor.get_status(camera_id)["status"] == "online"


def test_camera_monitor_respects_manual_auto_start_pause(
    test_environment,
    monkeypatch,
):
    camera_id = create_camera(test_environment)
    started = []
    monkeypatch.setattr(camera_monitor_module.recording_manager, "is_recording", lambda _id: False)
    monkeypatch.setattr(
        camera_monitor_module.recording_manager,
        "start",
        lambda camera: started.append("recording"),
    )
    monkeypatch.setattr(camera_monitor_module.live_stream_manager, "is_live", lambda _id: False)
    monkeypatch.setattr(
        camera_monitor_module.live_stream_manager,
        "start",
        lambda camera: started.append("live"),
    )

    monitor = CameraMonitor(
        session_factory=test_environment["session_factory"],
        probe=lambda _url: {"available": True, "streams": [{"codec_type": "video"}]},
    )
    monitor.suppress_auto_start(camera_id, "recording")
    monitor.suppress_auto_start(camera_id, "live")
    monitor.check_once()

    assert started == []
