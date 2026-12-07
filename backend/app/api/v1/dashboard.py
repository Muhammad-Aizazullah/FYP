from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.db.session import get_db
from app.models.incident import Incident
from app.models.recording import Recording
from app.models.user import User
from app.services.camera_service import get_accessible_cameras
from app.services.notification_service import get_unread_count
from app.services.storage_service import get_storage_status
from app.workers.camera_monitor import camera_monitor
from app.workers.recording_manager import recording_manager

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])
MANAGER_ROLES = {"main_admin", "admin"}


@router.get("/summary")
def dashboard_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cameras = get_accessible_cameras(db, current_user)
    camera_ids = {camera.id for camera in cameras}
    camera_statuses = camera_monitor.get_all_statuses(cameras)

    active_recordings = recording_manager.active_recordings()
    if current_user.role not in MANAGER_ROLES:
        accessible_camera_ids = {str(value) for value in camera_ids}
        active_recordings = [
            item
            for item in active_recordings
            if item["camera_id"] in accessible_camera_ids
        ]

    recording_query = select(func.count(Recording.id))
    recent_recording_query = select(func.count(Recording.id)).where(
        Recording.status == "completed",
        Recording.started_at >= datetime.now(UTC) - timedelta(hours=24),
    )

    if current_user.role not in MANAGER_ROLES:
        if camera_ids:
            recording_query = recording_query.where(Recording.camera_id.in_(camera_ids))
            recent_recording_query = recent_recording_query.where(
                Recording.camera_id.in_(camera_ids)
            )
        else:
            recording_query = recording_query.where(Recording.id.is_(None))
            recent_recording_query = recent_recording_query.where(Recording.id.is_(None))

    total_recordings = int(db.scalar(recording_query) or 0)
    recent_recordings = int(db.scalar(recent_recording_query) or 0)

    active_incident_query = select(func.count(Incident.id)).where(Incident.status == "active")
    if current_user.role not in MANAGER_ROLES:
        if camera_ids:
            active_incident_query = active_incident_query.where(Incident.camera_id.in_(camera_ids))
        else:
            active_incident_query = active_incident_query.where(Incident.id.is_(None))

    active_incidents = int(db.scalar(active_incident_query) or 0)
    storage = get_storage_status()

    return {
        "cameras": {
            "total": len(cameras),
            "active": sum(camera.is_active for camera in cameras),
            "online": sum(item["status"] == "online" for item in camera_statuses),
            "offline": sum(item["status"] == "offline" for item in camera_statuses),
            "degraded": sum(item["status"] == "degraded" for item in camera_statuses),
            "unknown": sum(item["status"] == "unknown" for item in camera_statuses),
        },
        "recordings": {
            "active": len(active_recordings),
            "completed_last_24_hours": recent_recordings,
            "total": total_recordings,
        },
        "incidents": {"active": active_incidents},
        "notifications": {"unread": get_unread_count(db, current_user.id)},
        "storage": {
            "maximum_bytes": storage["maximum_bytes"],
            "used_bytes": storage["used_bytes"],
            "available_bytes": storage["available_bytes"],
            "usage_percent": storage["usage_percent"],
            "can_record": storage["can_record"],
            "retention_days": storage["retention_days"],
        },
        "generated_at": datetime.now(UTC),
    }
