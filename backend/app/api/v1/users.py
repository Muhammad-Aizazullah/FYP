import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.v1.auth import validate_csrf
from app.core.config import get_settings
from app.core.email import send_invitation_email
from app.core.invitations import accept_invitation, create_invitation
from app.core.permissions import (
    MAIN_ADMIN,
    can_manage_user,
    require_user_management_access,
    validate_invited_role,
)
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.models.user_session import UserSession
from app.schemas.users import (
    InvitationAcceptRequest,
    InvitationCreateRequest,
    InvitationResponse,
    ManagedUserResponse,
    UserStatusUpdateRequest,
)

router = APIRouter(prefix="/api/users", tags=["User Management"])


@router.get("", response_model=list[ManagedUserResponse])
def list_users(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_user_management_access(current_user)

    query = select(User).order_by(User.created_at.desc())

    if current_user.role != MAIN_ADMIN:
        query = query.where(User.role == "security_operator")

    return db.scalars(query).all()


@router.post(
    "/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
def invite_user(
    payload: InvitationCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_csrf(request)
    require_user_management_access(current_user)
    validate_invited_role(current_user, payload.role)

    settings = get_settings()

    try:
        invitation, token = create_invitation(
            db=db,
            full_name=payload.full_name,
            email=str(payload.email),
            role=payload.role,
            created_by=current_user,
        )

        invitation_url = f"{settings.frontend_origin.rstrip('/')}/accept-invitation?token={token}"

        smtp_ready = bool(
            getattr(settings, "smtp_host", "")
            and getattr(settings, "smtp_from_email", "")
        )
        if settings.app_env.lower() == "production" or smtp_ready:
            send_invitation_email(
                recipient=invitation.email,
                full_name=invitation.full_name,
                invitation_url=invitation_url,
                expires_at=invitation.expires_at,
            )
            invitation_url = None

        db.commit()

        return {
            "message": "Invitation created successfully.",
            "invitation_url": invitation_url,
            "expires_at": invitation.expires_at,
        }

    except RuntimeError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Invitation email could not be sent. Check SMTP configuration.",
        ) from exc
    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except Exception:
        db.rollback()
        raise


@router.post(
    "/accept-invitation",
    response_model=ManagedUserResponse,
)
def accept_user_invitation(
    payload: InvitationAcceptRequest,
    db: Session = Depends(get_db),
):
    try:
        user = accept_invitation(
            db=db,
            token=payload.token,
            password=payload.password,
        )

        db.commit()
        db.refresh(user)

        return user

    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except Exception:
        db.rollback()
        raise


@router.patch(
    "/{user_id}/status",
    response_model=ManagedUserResponse,
)
def update_user_status(
    user_id: uuid.UUID,
    payload: UserStatusUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_csrf(request)
    require_user_management_access(current_user)

    target_user = db.get(User, user_id)

    if target_user is None or not can_manage_user(current_user, target_user):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    if target_user.is_active and not payload.is_active:
        db.execute(
            update(UserSession)
            .where(
                UserSession.user_id == target_user.id,
                UserSession.revoked_at.is_(None),
            )
            .values(revoked_at=func.now())
        )

    target_user.is_active = payload.is_active

    db.commit()
    db.refresh(target_user)

    return target_user
