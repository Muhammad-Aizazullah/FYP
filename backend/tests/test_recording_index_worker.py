import uuid
from datetime import UTC, datetime

from app.models.recording import Recording
from app.workers.recording_index_worker import RecordingIndexWorker


def create_recording(test_environment):
    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=None,
            camera_name_snapshot="Index Worker Camera",
            file_name=f"{uuid.uuid4()}.mp4",
            file_path=f"/tmp/{uuid.uuid4()}.mp4",
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=30,
            file_size_bytes=100,
            index_status="pending",
            index_attempts=0,
        )
        db.add(recording)
        db.commit()
        return recording.id


def test_worker_does_not_run_when_ai_indexing_is_disabled(test_environment, monkeypatch):
    monkeypatch.setattr(
        "app.workers.recording_index_worker.get_settings",
        lambda: type("Settings", (), {"ai_indexing_enabled": False})(),
    )
    worker = RecordingIndexWorker(test_environment["session_factory"])

    assert worker.run_once() is False


def test_worker_marks_recording_indexed_after_success(test_environment, monkeypatch):
    recording_id = create_recording(test_environment)
    monkeypatch.setattr(
        "app.workers.recording_index_worker.get_settings",
        lambda: type("Settings", (), {"ai_indexing_enabled": True})(),
    )

    def fake_index(session_factory, value):
        with session_factory() as db:
            recording = db.get(Recording, value)
            recording.index_status = "completed"
            recording.indexed_at = datetime.now(UTC)
            db.commit()
        return 3

    monkeypatch.setattr(
        "app.workers.recording_index_worker.index_recording",
        fake_index,
    )
    worker = RecordingIndexWorker(test_environment["session_factory"])

    assert worker.run_once() is True

    with test_environment["session_factory"]() as db:
        recording = db.get(Recording, recording_id)
        assert recording.index_status == "completed"
        assert recording.index_attempts == 1


def test_worker_records_failure_and_limits_attempts(test_environment, monkeypatch):
    recording_id = create_recording(test_environment)
    monkeypatch.setattr(
        "app.workers.recording_index_worker.get_settings",
        lambda: type("Settings", (), {"ai_indexing_enabled": True})(),
    )
    monkeypatch.setattr(
        "app.workers.recording_index_worker.index_recording",
        lambda *_args: (_ for _ in ()).throw(RuntimeError("model unavailable")),
    )
    worker = RecordingIndexWorker(test_environment["session_factory"])

    assert worker.run_once() is True
    assert worker.run_once() is True
    assert worker.run_once() is True
    assert worker.run_once() is False

    with test_environment["session_factory"]() as db:
        recording = db.get(Recording, recording_id)
        assert recording.index_status == "failed"
        assert recording.index_attempts == 3
        assert "model unavailable" in recording.index_error
