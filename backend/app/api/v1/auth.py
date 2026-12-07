import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.authentication import authenticate_user
from app.core.config import get_settings
from app.core.csrf import create_csrf_token, verify_csrf_token
from app.core.email import send_password_reset_email
from app.core.login_rate_limit import (
    build_login_rate_limit_key,
    clear_login_rate_limit,
    get_lockout_seconds,
    record_failed_attempt,
)
from app.core.passwords import hash_password, verify_password
from app.core.sessions import create_session, revoke_session
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.models.user_session import UserSession
from app.schemas.auth import (
    AuthMessage,
    ChangePasswordRequest,
    CSRFResponse,
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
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


@router.post("/forgot-password", response_model=AuthMessage)
def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    validate_csrf(request)
    generic_message = (
        "If an eligible account exists for that email, a password reset link will be sent."
    )
    user = db.scalar(
        select(User).where(func.lower(User.email) == str(payload.email).lower())
    )

    if user is None or not user.is_active or not user.is_verified:
        return {"message": generic_message}

    now = datetime.now(UTC)
    latest_token = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id)
        .order_by(PasswordResetToken.created_at.desc())
        .limit(1)
    )

    if latest_token is not None:
        created_at = latest_token.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        if created_at > now - timedelta(seconds=60):
            return {"message": generic_message}

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = now + timedelta(minutes=30)

    try:
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        reset_token = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        db.add(reset_token)
        reset_url = (
            f"{get_settings().frontend_origin.rstrip('/')}/reset-password"
            f"?token={raw_token}"
        )
        send_password_reset_email(
            recipient=user.email,
            full_name=user.full_name,
            reset_url=reset_url,
            expires_at=expires_at,
        )
        db.commit()
    except Exception:
        db.rollback()
        return {"message": generic_message}

    return {"message": generic_message}


@router.post("/reset-password", response_model=AuthMessage)
def reset_password(
    payload: PasswordResetConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    validate_csrf(request)
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    now = datetime.now(UTC)

    reset_token = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == token_hash)
        .with_for_update()
    )

    if reset_token is None or reset_token.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link is invalid or expired.",
        )

    expires_at = reset_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    if expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link is invalid or expired.",
        )

    user = db.get(User, reset_token.user_id)
    if user is None or not user.is_active or not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link is invalid or expired.",
        )

    try:
        user.password_hash = hash_password(payload.new_password)
        db.execute(
            update(UserSession)
            .where(
                UserSession.user_id == user.id,
                UserSession.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"message": "Password reset successfully. Please sign in with your new password."}


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return current_user
