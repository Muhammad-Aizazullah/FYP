from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.auth import get_current_user
from app.core.config import get_settings
from app.models.user import User

router = APIRouter(prefix="/api/system", tags=["System Settings"])
MANAGER_ROLES = {"main_admin", "admin"}


@router.get("/settings")
def get_system_settings(
    current_user: User = Depends(get_current_user),
):
    if current_user.role not in MANAGER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view system settings.",
        )

    settings = get_settings()

    return {
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "session": {
            "max_age_seconds": settings.session_max_age,
            "secure_cookie": settings.session_cookie_secure,
            "same_site": settings.session_cookie_samesite,
        },
        "storage": {
            "maximum_gb": settings.max_storage_gb,
            "reserve_gb": settings.storage_reserve_gb,
            "retention_days": min(14, max(1, settings.recording_retention_days)),
        },
        "management": {
            "editable_in_app": False,
            "source": "deployment_environment",
        },
        "email": {
            "delivery_configured": bool(
                settings.smtp_host and settings.smtp_from_email
            ),
        },
        "ai": {
            "indexing_enabled": settings.ai_indexing_enabled,
            "model_id": settings.clip_model_id,
            "frame_interval_seconds": settings.ai_frame_interval_seconds,
            "maximum_frames_per_recording": settings.ai_max_frames_per_recording,
            "maximum_upload_mb": settings.ai_max_upload_mb,
        },
        "object_detection": {
            "enabled": settings.object_detection_enabled,
            "model_path": settings.yolo_model_path,
            "confidence_threshold": settings.object_detection_confidence,
            "frame_interval_seconds": settings.object_detection_frame_interval_seconds,
            "maximum_frames_per_recording": settings.object_detection_max_frames,
        },
    }
