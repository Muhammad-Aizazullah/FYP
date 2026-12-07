from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.recording import Recording
from app.services.storage_service import validate_storage_file_path


def recover_interrupted_recordings(
    db: Session,
    now: datetime | None = None,
) -> dict:
    current_time = now or datetime.now(UTC)

    recordings = db.scalars(select(Recording).where(Recording.status == "recording")).all()

    recovered_count = 0
    missing_file_count = 0

    for recording in recordings:
        try:
            file_path = validate_storage_file_path(recording.file_path)
            file_size = file_path.stat().st_size if file_path.is_file() else 0
        except (OSError, ValueError):
            file_size = 0

        started_at = recording.started_at

        if started_at.tzinfo is None:
            started_at = started_at.replace(tzinfo=UTC)

        recording.status = "failed"
        recording.ended_at = current_time
        recording.duration_seconds = max(
            0,
            int((current_time - started_at).total_seconds()),
        )
        recording.file_size_bytes = file_size

        recovered_count += 1

        if file_size == 0:
            missing_file_count += 1

    db.commit()

    return {
        "recovered_count": recovered_count,
        "missing_file_count": missing_file_count,
    }
