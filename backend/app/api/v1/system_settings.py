from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.v1.auth import validate_csrf
from app.core.config import get_settings
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.system_setting import SystemSetting
from app.models.user import User
from app.schemas.system_settings import StoragePolicyUpdate
from app.services.system_settings_service import STORAGE_POLICY_KEY, get_storage_policy

router = APIRouter(prefix="/api/system", tags=["System Settings"])
MANAGER_ROLES = {"main_admin", "admin"}


@router.get("/settings")
def get_system_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role not in MANAGER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view system settings.",
        )

    settings = get_settings()
    storage_policy = get_storage_policy(db)

    return {
        "app_name": settings.app_name,
        "environment": settings.app_env,
        "session": {
            "max_age_seconds": settings.session_max_age,
            "secure_cookie": settings.session_cookie_secure,
            "same_site": settings.session_cookie_samesite,
        },
        "storage": storage_policy,
        "permissions": {
            "can_edit_storage_policy": current_user.role == "main_admin",
        },
        "management": {
            "editable_in_app": current_user.role == "main_admin",
            "source": "database_with_environment_defaults",
        },
        "email": {
            "delivery_configured": bool(
                settings.smtp_host and settings.smtp_from_email
            ),
        },
    }


@router.put("/settings/storage-policy")
def update_storage_policy(
    payload: StoragePolicyUpdate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_csrf(request)

    if current_user.role != "main_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the Main Admin can change the global storage policy.",
        )

    values = payload.model_dump()
    setting = db.get(SystemSetting, STORAGE_POLICY_KEY)

    if setting is None:
        setting = SystemSetting(
            key=STORAGE_POLICY_KEY,
            value=values,
            updated_by=current_user.id,
        )
        db.add(setting)
    else:
        setting.value = values
        setting.updated_by = current_user.id

    db.commit()

    return {
        "message": "Storage policy updated successfully.",
        "storage": values,
    }
