from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import app.workers.storage_monitor as storage_monitor_module
from app.models.recording import Recording
from app.services import recovery_service
from app.workers.retention_worker import RetentionWorker
from app.workers.storage_monitor import StorageMonitor


def test_recovery_marks_interrupted_recording_failed(
    test_environment,
    tmp_path,
    monkeypatch,
):
    recording_file = tmp_path / "interrupted.mp4"
    recording_file.write_bytes(b"recording-data")

    monkeypatch.setattr(
        recovery_service,
        "validate_storage_file_path",
        lambda value: Path(value),
    )

    started_at = datetime.now(UTC) - timedelta(minutes=10)

    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=None,
            camera_name_snapshot="Recovery Camera",
            file_name="interrupted.mp4",
            file_path=str(recording_file),
            status="recording",
            started_at=started_at,
            duration_seconds=0,
            file_size_bytes=0,
        )

        db.add(recording)
        db.commit()
        recording_id = recording.id

    with test_environment["session_factory"]() as db:
        result = recovery_service.recover_interrupted_recordings(db)

    assert result["recovered_count"] == 1
    assert result["missing_file_count"] == 0

    with test_environment["session_factory"]() as db:
        recovered = db.get(Recording, recording_id)

        assert recovered.status == "failed"
        assert recovered.ended_at is not None
        assert recovered.file_size_bytes == len(b"recording-data")


def test_recovery_keeps_missing_file_recording_failed(
    test_environment,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        recovery_service,
        "validate_storage_file_path",
        lambda value: Path(value),
    )

    with test_environment["session_factory"]() as db:
        recording = Recording(
            camera_id=None,
            camera_name_snapshot="Missing Camera",
            file_name="missing.mp4",
            file_path=str(tmp_path / "missing.mp4"),
            status="recording",
            started_at=datetime.now(UTC) - timedelta(minutes=5),
            duration_seconds=0,
            file_size_bytes=0,
        )

        db.add(recording)
        db.commit()

    with test_environment["session_factory"]() as db:
        result = recovery_service.recover_interrupted_recordings(db)

    assert result["recovered_count"] == 1
    assert result["missing_file_count"] == 1


def test_storage_monitor_stops_recordings_when_storage_is_low(
    monkeypatch,
):
    camera_id = uuid4()
    stopped = []

    monkeypatch.setattr(
        storage_monitor_module,
        "get_storage_status",
        lambda: {"available_bytes": 0},
    )

    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "active_recordings",
        lambda: [{"camera_id": str(camera_id)}],
    )

    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "stop",
        lambda value: stopped.append(value) or True,
    )

    monitor = StorageMonitor()
    result = monitor.check_once()

    assert result["storage_safe"] is False
    assert result["stopped_recordings"] == 1
    assert stopped == [camera_id]


def test_storage_monitor_does_not_stop_recordings_when_storage_is_safe(
    monkeypatch,
):
    monkeypatch.setattr(
        storage_monitor_module,
        "get_storage_status",
        lambda: {"available_bytes": 1024**3},
    )

    monkeypatch.setattr(
        storage_monitor_module.recording_manager,
        "active_recordings",
        lambda: [],
    )

    monitor = StorageMonitor()
    result = monitor.check_once()

    assert result["storage_safe"] is True
    assert result["stopped_recordings"] == 0


def test_retention_worker_runs_cleanup(
    test_environment,
    monkeypatch,
):
    import app.workers.retention_worker as retention_module

    expected = {
        "deleted_count": 2,
        "deleted_bytes": 1024,
        "failed_count": 0,
        "retention_days": 14,
    }

    monkeypatch.setattr(
        retention_module,
        "cleanup_expired_recordings",
        lambda _db: expected,
    )

    worker = RetentionWorker(
        session_factory=test_environment["session_factory"],
    )

    assert worker.run_once() == expected
