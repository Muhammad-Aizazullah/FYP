from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.recording import Recording
from app.services.storage_service import validate_storage_file_path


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
        )
    ).all()

    deleted_count = 0
    deleted_bytes = 0
    failed_count = 0

    for recording in expired_recordings:
        try:
            file_path = validate_storage_file_path(recording.file_path)

            if file_path.exists():
                file_size = file_path.stat().st_size
                file_path.unlink()
            else:
                file_size = recording.file_size_bytes

            deleted_bytes += file_size
            db.delete(recording)
            deleted_count += 1

        except (OSError, ValueError):
            failed_count += 1

    db.commit()

    return {
        "deleted_count": deleted_count,
        "deleted_bytes": deleted_bytes,
        "failed_count": failed_count,
        "retention_days": retention_days,
    }
