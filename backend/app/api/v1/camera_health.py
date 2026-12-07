import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.services.camera_service import (
    get_accessible_cameras,
    get_camera,
    user_can_access_camera,
)
from app.workers.camera_monitor import camera_monitor

router = APIRouter(prefix="/api/cameras", tags=["Camera Health"])


@router.get("/health")
def list_camera_health(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cameras = get_accessible_cameras(db, current_user)

    statuses = {item["camera_id"]: item for item in camera_monitor.get_all_statuses(cameras)}

    return {
        "items": [
            {
                "camera_id": str(camera.id),
                "camera_name": camera.name,
                **statuses[str(camera.id)],
            }
            for camera in cameras
        ],
        "total": len(cameras),
    }


@router.get("/{camera_id}/health")
def get_camera_health(
    camera_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    camera = get_camera(db, camera_id)

    if camera is None or not user_can_access_camera(db, current_user, camera_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found.",
        )

    return {
        "camera_id": str(camera.id),
        "camera_name": camera.name,
        **camera_monitor.get_status(camera_id),
    }
