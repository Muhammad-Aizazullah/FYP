from datetime import UTC, datetime, timedelta
from pathlib import Path
import uuid

from app.models.recording import Recording
from app.services import retention_service


def test_retention_removes_recording_and_semantic_frame_directory(
    test_environment,
    tmp_path,
    monkeypatch,
):
    media_file = tmp_path / "recording.mp4"
    media_file.write_bytes(b"video-data")
    recording_id = uuid.uuid4()
    index_directory = tmp_path / "search-index" / str(recording_id)
    index_directory.mkdir(parents=True)
    frame_file = index_directory / "frame_000001.jpg"
    frame_file.write_bytes(b"frame-data")

    old_date = datetime.now(UTC) - timedelta(days=30)
    with test_environment["session_factory"]() as db:
        recording = Recording(
            id=recording_id,
            camera_id=None,
            camera_name_snapshot="Old Camera",
            file_name="recording.mp4",
            file_path=str(media_file),
            status="completed",
            started_at=old_date,
            ended_at=old_date,
            duration_seconds=60,
            file_size_bytes=10,
            index_status="completed",
            index_attempts=1,
            indexed_at=old_date,
        )
        db.add(recording)
        db.commit()

        monkeypatch.setattr(
            retention_service,
            "get_settings",
            lambda: type("Settings", (), {"recording_retention_days": 14})(),
        )
        monkeypatch.setattr(retention_service, "get_storage_path", lambda: tmp_path)
        monkeypatch.setattr(
            retention_service,
            "get_recording_index_path",
            lambda _value: index_directory,
        )
        monkeypatch.setattr(
            retention_service,
            "validate_storage_file_path",
            lambda value: Path(value),
        )

        result = retention_service.cleanup_expired_recordings(
            db,
            now=datetime.now(UTC),
        )

        assert result["deleted_count"] == 1
        assert result["deleted_bytes"] == len(b"video-data") + len(b"frame-data")
        assert not media_file.exists()
        assert not index_directory.exists()
        assert db.get(Recording, recording_id) is None
