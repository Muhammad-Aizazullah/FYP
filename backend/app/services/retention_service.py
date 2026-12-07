import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.recording import Recording
from app.services.storage_service import (
    get_recording_index_path,
    get_storage_path,
    validate_storage_file_path,
)


def cleanup_expired_recordings(
    db: Session,
    now: datetime | None = None,
) -> dict:
    settings = get_settings()
    retention_days = min(14, max(1, settings.recording_retention_days))

    current_time = now or datetime.now(UTC)
    cutoff = current_time - timedelta(days=retention_days)

    expired_recordings = db.scalars(
        select(Recording).where(
            Recording.started_at < cutoff,
            Recording.status != "recording",
            Recording.index_status != "processing",
            Recording.detection_status != "processing",
        )
    ).all()

    deleted_count = 0
    deleted_bytes = 0
    failed_count = 0
    staged_files: list[tuple[Path, Path]] = []
    staging_directory = get_storage_path() / f".retention-{uuid.uuid4().hex}"

    for recording in expired_recordings:
        recording_staged: list[tuple[Path, Path]] = []
        try:
            file_path = validate_storage_file_path(recording.file_path)
            index_path = get_recording_index_path(str(recording.id))

            if file_path.exists() and not file_path.is_file():
                failed_count += 1
                continue

            file_size = (
                file_path.stat().st_size
                if file_path.is_file()
                else recording.file_size_bytes
            )

            if file_path.is_file():
                staging_directory.mkdir(parents=True, exist_ok=True)
                staged_path = staging_directory / uuid.uuid4().hex
                file_path.replace(staged_path)
                recording_staged.append((staged_path, file_path))

            if index_path.exists():
                if index_path.is_dir():
                    file_size += sum(
                        item.stat().st_size
                        for item in index_path.rglob("*")
                        if item.is_file() and not item.is_symlink()
                    )
                elif index_path.is_file():
                    file_size += index_path.stat().st_size

                staging_directory.mkdir(parents=True, exist_ok=True)
                staged_index = staging_directory / uuid.uuid4().hex
                index_path.replace(staged_index)
                recording_staged.append((staged_index, index_path))

            staged_files.extend(recording_staged)
            deleted_bytes += file_size
            db.delete(recording)
            deleted_count += 1
        except (OSError, ValueError):
            for staged_path, original_path in reversed(recording_staged):
                try:
                    if staged_path.exists():
                        original_path.parent.mkdir(parents=True, exist_ok=True)
                        staged_path.replace(original_path)
                except OSError:
                    pass
            failed_count += 1

    try:
        db.commit()
    except Exception:
        db.rollback()
        for staged_path, original_path in reversed(staged_files):
            try:
                original_path.parent.mkdir(parents=True, exist_ok=True)
                if staged_path.exists():
                    staged_path.replace(original_path)
            except OSError:
                pass
        shutil.rmtree(staging_directory, ignore_errors=True)
        raise

    shutil.rmtree(staging_directory, ignore_errors=True)

    return {
        "deleted_count": deleted_count,
        "deleted_bytes": deleted_bytes,
        "failed_count": failed_count,
        "retention_days": retention_days,
    }
