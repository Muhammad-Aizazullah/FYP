from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.recording import Recording
from app.services import retention_service, storage_service


def test_storage_status_calculates_usage(tmp_path, monkeypatch):
    (tmp_path / "sample.mp4").write_bytes(b"x" * 1024)

    settings = SimpleNamespace(
        storage_path=str(tmp_path),
        max_storage_gb=100,
        storage_reserve_gb=5,
        recording_retention_days=14,
    )

    monkeypatch.setattr(storage_service, "get_settings", lambda: settings)
    monkeypatch.setattr(
        storage_service,
        "get_storage_policy",
        lambda _db, _settings: {
            "maximum_gb": 100,
            "reserve_gb": 5,
            "retention_days": 14,
        },
    )

    result = storage_service.get_storage_status()

    assert result["used_bytes"] == 1024
    assert result["maximum_bytes"] == 100 * 1024**3
    assert result["reserve_bytes"] == 5 * 1024**3
    assert result["retention_days"] == 14
    assert result["can_record"] is True


def test_storage_rejects_negative_recording_size(tmp_path, monkeypatch):
    settings = SimpleNamespace(
        storage_path=str(tmp_path),
        max_storage_gb=100,
        storage_reserve_gb=5,
        recording_retention_days=14,
    )

    monkeypatch.setattr(storage_service, "get_settings", lambda: settings)

    assert storage_service.can_start_recording(-1) is False


def test_storage_path_rejects_outside_directory(tmp_path, monkeypatch):
    storage_root = tmp_path / "storage"
    storage_root.mkdir()

    settings = SimpleNamespace(storage_path=str(storage_root))
    monkeypatch.setattr(storage_service, "get_settings", lambda: settings)

    outside_path = tmp_path / "outside.mp4"

    try:
        storage_service.validate_storage_file_path(str(outside_path))
    except ValueError:
        pass
    else:
        raise AssertionError("Outside storage path should be rejected.")


def test_cleanup_removes_expired_recordings_but_keeps_active(
    tmp_path,
    monkeypatch,
):
    settings = SimpleNamespace(
        storage_path=str(tmp_path),
        max_storage_gb=100,
        storage_reserve_gb=5,
        recording_retention_days=14,
    )

    monkeypatch.setattr(retention_service, "get_settings", lambda: settings)
    monkeypatch.setattr(storage_service, "get_settings", lambda: settings)

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    old_time = datetime.now(UTC) - timedelta(days=20)

    completed_file = tmp_path / "completed.mp4"
    completed_file.write_bytes(b"completed")

    active_file = tmp_path / "active.mp4"
    active_file.write_bytes(b"active")

    try:
        with Session(engine) as db:
            completed = Recording(
                camera_id=None,
                camera_name_snapshot="Old Camera",
                file_name="completed.mp4",
                file_path=str(completed_file),
                status="completed",
                started_at=old_time,
                duration_seconds=60,
                file_size_bytes=9,
            )

            active = Recording(
                camera_id=None,
                camera_name_snapshot="Active Camera",
                file_name="active.mp4",
                file_path=str(active_file),
                status="recording",
                started_at=old_time,
                duration_seconds=0,
                file_size_bytes=6,
            )

            db.add_all([completed, active])
            db.commit()

            result = retention_service.cleanup_expired_recordings(db)

            assert result["deleted_count"] == 1
            assert result["failed_count"] == 0
            assert completed_file.exists() is False
            assert active_file.exists() is True

            remaining = db.scalars(select(Recording)).all()

            assert len(remaining) == 1
            assert remaining[0].status == "recording"
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def test_retention_restores_files_when_database_commit_fails(
    tmp_path,
    monkeypatch,
):
    settings = SimpleNamespace(
        storage_path=str(tmp_path),
        max_storage_gb=100,
        storage_reserve_gb=5,
        recording_retention_days=14,
    )

    monkeypatch.setattr(retention_service, "get_settings", lambda: settings)
    monkeypatch.setattr(storage_service, "get_settings", lambda: settings)

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    recording_file = tmp_path / "expired.mp4"
    recording_file.write_bytes(b"important-recording")
    old_time = datetime.now(UTC) - timedelta(days=20)

    try:
        with Session(engine) as db:
            recording = Recording(
                camera_id=None,
                camera_name_snapshot="Retention Camera",
                file_name="expired.mp4",
                file_path=str(recording_file),
                status="completed",
                started_at=old_time,
                duration_seconds=60,
                file_size_bytes=19,
            )
            db.add(recording)
            db.commit()
            recording_id = recording.id

        def fail_commit(_self):
            raise RuntimeError("Database commit failed")

        monkeypatch.setattr(Session, "commit", fail_commit)

        with Session(engine) as db:
            try:
                retention_service.cleanup_expired_recordings(db)
            except RuntimeError as exc:
                assert str(exc) == "Database commit failed"
            else:
                raise AssertionError("Cleanup should propagate database commit failures.")

        assert recording_file.read_bytes() == b"important-recording"

        monkeypatch.undo()

        with Session(engine) as db:
            assert db.get(Recording, recording_id) is not None
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()
