import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.auth import validate_csrf
from app.core.config import get_settings
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.camera_permission import CameraPermission
from app.models.detection_event import DetectionEvent
from app.models.recording import Recording
from app.models.user import User

router = APIRouter(prefix="/api/detections", tags=["Object Detection"])
MANAGER_ROLES = {"main_admin", "admin"}


def scoped_detection_query(user: User):
    query = (
        select(DetectionEvent, Recording)
        .join(Recording, Recording.id == DetectionEvent.recording_id)
        .where(
            Recording.status == "completed",
            Recording.detection_status == "completed",
        )
    )

    if user.role not in MANAGER_ROLES:
        query = query.join(
            CameraPermission,
            CameraPermission.camera_id == Recording.camera_id,
        ).where(CameraPermission.user_id == user.id)

    return query


@router.get("/status")
def get_detection_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recording_query = select(Recording)
    if current_user.role not in MANAGER_ROLES:
        recording_query = recording_query.join(
            CameraPermission,
            CameraPermission.camera_id == Recording.camera_id,
        ).where(CameraPermission.user_id == current_user.id)

    indexed_query = select(func.count()).select_from(
        recording_query.where(
            Recording.status == "completed",
            Recording.detection_status == "completed",
        ).subquery()
    )
    pending_query = select(func.count()).select_from(
        recording_query.where(
            Recording.status == "completed",
            Recording.detection_status.in_(["pending", "processing"]),
        ).subquery()
    )
    failed_query = select(func.count()).select_from(
        recording_query.where(
            Recording.status == "completed",
            Recording.detection_status == "failed",
        ).subquery()
    )

    events_query = select(func.count(DetectionEvent.id)).join(
        Recording,
        Recording.id == DetectionEvent.recording_id,
    ).where(
        Recording.status == "completed",
        Recording.detection_status == "completed",
    )
    if current_user.role not in MANAGER_ROLES:
        events_query = events_query.join(
            CameraPermission,
            CameraPermission.camera_id == Recording.camera_id,
        ).where(CameraPermission.user_id == current_user.id)

    return {
        "enabled": get_settings().object_detection_enabled,
        "indexed_recordings": int(db.scalar(indexed_query) or 0),
        "pending_recordings": int(db.scalar(pending_query) or 0),
        "failed_recordings": int(db.scalar(failed_query) or 0),
        "detection_events": int(db.scalar(events_query) or 0),
    }


@router.get("")
def list_detection_events(
    camera_id: uuid.UUID | None = None,
    recording_id: uuid.UUID | None = None,
    class_name: str | None = Query(default=None, min_length=1, max_length=100),
    from_time: datetime | None = None,
    to_time: datetime | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = scoped_detection_query(current_user)

    if camera_id is not None:
        query = query.where(Recording.camera_id == camera_id)
    if recording_id is not None:
        query = query.where(Recording.id == recording_id)
    if class_name is not None:
        query = query.where(
            func.lower(DetectionEvent.class_name) == class_name.strip().lower()
        )
    if from_time is not None:
        query = query.where(DetectionEvent.detected_at >= from_time)
    if to_time is not None:
        query = query.where(DetectionEvent.detected_at <= to_time)

    rows = db.execute(
        query.order_by(DetectionEvent.detected_at.desc()).limit(limit)
    ).all()

    return [
        {
            "id": str(event.id),
            "recording_id": str(recording.id),
            "camera_id": str(recording.camera_id) if recording.camera_id else None,
            "camera_name": event.camera_name_snapshot,
            "detected_at": event.detected_at,
            "timestamp_seconds": event.timestamp_seconds,
            "class_id": event.class_id,
            "class_name": event.class_name,
            "confidence": event.confidence,
            "track_id": event.track_id,
            "bounding_box": event.bounding_box,
            "playback_url": (
                f"/api/recordings/{recording.id}/playback"
                f"#t={event.timestamp_seconds}"
            ),
        }
        for event, recording in rows
    ]


@router.post("/reindex/{recording_id}", status_code=status.HTTP_202_ACCEPTED)
def request_detection_reindex(
    recording_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)

    if not get_settings().object_detection_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Object detection is disabled. Enable OBJECT_DETECTION_ENABLED.",
        )

    if current_user.role not in MANAGER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to reprocess recordings.",
        )

    recording = db.get(Recording, recording_id)
    if recording is None:
        raise HTTPException(status_code=404, detail="Recording not found.")
    if recording.detection_status == "processing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This recording is already being processed.",
        )
    if recording.status != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only completed recordings can be processed.",
        )

    recording.detection_status = "pending"
    recording.detection_attempts = 0
    recording.detection_error = None
    recording.detected_at = None
    db.commit()

    return {
        "recording_id": str(recording_id),
        "detection_status": "pending",
    }
