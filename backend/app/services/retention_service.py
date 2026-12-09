import shutil
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.recording import Recording
from app.services.storage_service import get_storage_path, validate_storage_file_path
from app.services.system_settings_service import get_storage_policy


def cleanup_expired_recordings(
    db: Session,
    now: datetime | None = None,
) -> dict:
    retention_days = get_storage_policy(db, get_settings())["retention_days"]

    current_time = now or datetime.now(UTC)
    cutoff = current_time - timedelta(days=retention_days)

    expired_recordings = db.scalars(
        select(Recording).where(
            Recording.started_at < cutoff,
            Recording.status != "recording",
        )
    ).all()

    deleted_count = 0
    deleted_bytes = 0
    failed_count = 0
    staged_files: list[tuple[Path, Path]] = []
    staging_directory = get_storage_path() / f".retention-{uuid.uuid4().hex}"

    for recording in expired_recordings:
        try:
            file_path = validate_storage_file_path(recording.file_path)

            if file_path.exists():
                if not file_path.is_file():
                    failed_count += 1
                    continue

                file_size = file_path.stat().st_size
                staging_directory.mkdir(parents=True, exist_ok=True)
                staged_path = staging_directory / uuid.uuid4().hex
                file_path.replace(staged_path)
                staged_files.append((staged_path, file_path))
            else:
                file_size = recording.file_size_bytes

            deleted_bytes += file_size
            db.delete(recording)
            deleted_count += 1

        except (OSError, ValueError):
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
