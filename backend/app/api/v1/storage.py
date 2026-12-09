from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user, validate_csrf
from app.core.permissions import ADMIN, MAIN_ADMIN
from app.db.session import get_db
from app.models.user import User
from app.services.retention_service import cleanup_expired_recordings
from app.services.storage_service import get_storage_status

router = APIRouter(prefix="/api/storage", tags=["Storage"])


@router.get("/status")
def storage_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    status = get_storage_status(db)
    status.pop("storage_path", None)
    return status


@router.post("/cleanup")
def cleanup_storage(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)

    if current_user.role not in {MAIN_ADMIN, ADMIN}:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to manage storage.",
        )

    return cleanup_expired_recordings(db)
