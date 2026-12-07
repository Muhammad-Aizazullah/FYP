import hmac
from datetime import UTC, datetime

from sqlalchemy import update

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.authentication import authenticate_user
from app.core.config import get_settings
from app.core.csrf import create_csrf_token, verify_csrf_token
from app.core.passwords import hash_password, verify_password
from app.core.sessions import hash_session_token
from app.core.login_rate_limit import (
    build_login_rate_limit_key,
    clear_login_rate_limit,
    get_lockout_seconds,
    record_failed_attempt,
)
from app.core.sessions import create_session, revoke_session
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.models.user_session import UserSession
from app.schemas.auth import (
    AuthMessage,
    ChangePasswordRequest,
    CSRFResponse,
    LoginRequest,
    UserResponse,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def validate_csrf(request: Request) -> None:
    settings = get_settings()

    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get("X-CSRF-Token")

    if not cookie_token or not header_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed.",
        )

    if not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed.",
        )

    if not verify_csrf_token(cookie_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed.",
        )

    origin = request.headers.get("origin")

    if origin and origin.rstrip("/") != settings.frontend_origin.rstrip("/"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed.",
        )


@router.get("/csrf", response_model=CSRFResponse)
def get_csrf_token(response: Response):
    settings = get_settings()
    token = create_csrf_token()

    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=token,
        max_age=settings.session_max_age,
        httponly=False,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )

    return {"csrf_token": token}


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    validate_csrf(request)

    client_ip = request.client.host if request.client else "unknown"

    rate_limit_key = build_login_rate_limit_key(
        payload.email,
        client_ip,
    )

    remaining = get_lockout_seconds(db, rate_limit_key)

    if remaining is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again later.",
            headers={"Retry-After": str(remaining)},
        )

    user = authenticate_user(
        db,
        payload.email,
        payload.password,
    )

    if user is None:
        record_failed_attempt(db, rate_limit_key)
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    settings = get_settings()

    clear_login_rate_limit(db, rate_limit_key)
    token = create_session(db, user.id)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_max_age,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )

    return user


@router.post("/logout", response_model=AuthMessage)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    validate_csrf(request)

    settings = get_settings()
    token = request.cookies.get(settings.session_cookie_name)

    if token:
        revoke_session(db, token)
        db.commit()

    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=True,
        samesite=settings.session_cookie_samesite,
    )

    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        secure=settings.session_cookie_secure,
        httponly=False,
        samesite=settings.session_cookie_samesite,
    )

    return {"message": "Logged out successfully."}


@router.post("/change-password", response_model=AuthMessage)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_csrf(request)

    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    if verify_password(payload.new_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password.",
        )

    settings = get_settings()
    current_token = request.cookies.get(settings.session_cookie_name)

    if not current_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    try:
        current_user.password_hash = hash_password(payload.new_password)
        db.execute(
            update(UserSession)
            .where(
                UserSession.user_id == current_user.id,
                UserSession.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC))
        )

        replacement_token = create_session(db, current_user.id)
        db.commit()
    except Exception:
        db.rollback()
        raise

    response.set_cookie(
        key=settings.session_cookie_name,
        value=replacement_token,
        max_age=settings.session_max_age,
        httponly=True,
        secure=settings.session_cookie_secure,
        samesite=settings.session_cookie_samesite,
        path="/",
    )

    return {"message": "Password changed successfully. Other sessions were signed out."}


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user
