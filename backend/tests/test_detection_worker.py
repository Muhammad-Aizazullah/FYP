import uuid
from datetime import UTC, datetime

from app.models.recording import Recording
from app.workers.detection_worker import DetectionWorker


def create_recording(test_environment):
    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=None,
            camera_name_snapshot="Detection Worker Camera",
            file_name=f"{uuid.uuid4()}.mp4",
            file_path=f"/tmp/{uuid.uuid4()}.mp4",
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=30,
            file_size_bytes=100,
            detection_status="pending",
            detection_attempts=0,
        )
        db.add(recording)
        db.commit()
        return recording.id


def test_detection_worker_does_not_run_when_disabled(test_environment, monkeypatch):
    monkeypatch.setattr(
        "app.workers.detection_worker.get_settings",
        lambda: type("Settings", (), {"object_detection_enabled": False})(),
    )
    worker = DetectionWorker(test_environment["session_factory"])

    assert worker.run_once() is False


def test_detection_worker_marks_recording_completed(test_environment, monkeypatch):
    recording_id = create_recording(test_environment)
    monkeypatch.setattr(
        "app.workers.detection_worker.get_settings",
        lambda: type("Settings", (), {"object_detection_enabled": True})(),
    )

    def fake_detect(session_factory, value):
        with session_factory() as db:
            recording = db.get(Recording, value)
            recording.detection_status = "completed"
            recording.detected_at = datetime.now(UTC)
            db.commit()
        return 5

    monkeypatch.setattr(
        "app.workers.detection_worker.detect_recording",
        fake_detect,
    )
    worker = DetectionWorker(test_environment["session_factory"])

    assert worker.run_once() is True

    with test_environment["session_factory"]() as db:
        recording = db.get(Recording, recording_id)
        assert recording.detection_status == "completed"
        assert recording.detection_attempts == 1


def test_detection_worker_limits_failed_attempts(test_environment, monkeypatch):
    recording_id = create_recording(test_environment)
    monkeypatch.setattr(
        "app.workers.detection_worker.get_settings",
        lambda: type("Settings", (), {"object_detection_enabled": True})(),
    )
    monkeypatch.setattr(
        "app.workers.detection_worker.detect_recording",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("YOLO unavailable")),
    )
    worker = DetectionWorker(test_environment["session_factory"])

    assert worker.run_once() is True
    assert worker.run_once() is True
    assert worker.run_once() is True
    assert worker.run_once() is False

    with test_environment["session_factory"]() as db:
        recording = db.get(Recording, recording_id)
        assert recording.detection_status == "failed"
        assert recording.detection_attempts == 3
        assert "YOLO unavailable" in recording.detection_error
