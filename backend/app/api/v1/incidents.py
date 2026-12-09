from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.permissions import ADMIN, MAIN_ADMIN
from app.db.session import get_db
from app.models.user import User
from app.services.camera_service import user_can_access_camera
from app.services.incident_service import get_active_incidents, get_incidents

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


def serialize_incident(incident):
    return {
        "id": str(incident.id),
        "type": incident.incident_type,
        "camera_id": str(incident.camera_id) if incident.camera_id else None,
        "camera_name": incident.camera_name_snapshot,
        "status": incident.status,
        "details": incident.details,
        "started_at": incident.started_at,
        "resolved_at": incident.resolved_at,
    }




@router.get("")
def list_incidents(
    status: str | None = Query(default=None, pattern="^(active|resolved)$"),
    camera_id: UUID | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in {MAIN_ADMIN, ADMIN} and camera_id:
        if not user_can_access_camera(db, current_user, camera_id):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to view incidents for this camera.",
            )

    incidents = get_incidents(db, status=status, camera_id=camera_id)
    if current_user.role not in {MAIN_ADMIN, ADMIN}:
        incidents = [
            incident for incident in incidents
            if incident.camera_id
            and user_can_access_camera(db, current_user, incident.camera_id)
        ]
    return {"items": [serialize_incident(incident) for incident in incidents]}


@router.get("/active")
def list_active_incidents(
    camera_id: UUID | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in {MAIN_ADMIN, ADMIN} and camera_id:
        if not user_can_access_camera(db, current_user, camera_id):
            raise HTTPException(
                status_code=403,
                detail="You do not have permission to view incidents for this camera.",
            )

    incidents = get_active_incidents(db, camera_id=camera_id)

    if current_user.role in {MAIN_ADMIN, ADMIN}:
        visible_incidents = incidents
    else:
        visible_incidents = [
            incident
            for incident in incidents
            if incident.camera_id
            and user_can_access_camera(
                db,
                current_user,
                incident.camera_id,
            )
        ]

    return {"items": [serialize_incident(incident) for incident in visible_incidents]}
