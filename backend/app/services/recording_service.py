import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.camera_permission import CameraPermission
from app.models.recording import Recording

MANAGER_ROLES = {"main_admin", "admin"}


def get_recordings(
    db: Session,
    user,
    camera_id: uuid.UUID | None = None,
    status: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
):
    query = select(Recording)

    if user.role not in MANAGER_ROLES:
        query = query.join(
            CameraPermission,
            CameraPermission.camera_id == Recording.camera_id,
        ).where(CameraPermission.user_id == user.id)

    if camera_id:
        query = query.where(Recording.camera_id == camera_id)

    if status:
        query = query.where(Recording.status == status)

    if start_date:
        query = query.where(Recording.started_at >= start_date)

    if end_date:
        query = query.where(Recording.started_at <= end_date)

    count_query = select(func.count()).select_from(query.subquery())
    total = db.scalar(count_query) or 0

    items = db.scalars(
        query.order_by(Recording.started_at.desc()).offset(offset).limit(limit)
    ).all()

    return items, total


def get_recording(db: Session, recording_id: uuid.UUID):
    return db.get(Recording, recording_id)


def user_can_access_recording(db: Session, user, recording: Recording) -> bool:
    if user.role in MANAGER_ROLES:
        return True

    if recording.camera_id is None:
        return False

    return (
        db.scalar(
            select(CameraPermission.id).where(
                CameraPermission.camera_id == recording.camera_id,
                CameraPermission.user_id == user.id,
            )
        )
        is not None
    )
