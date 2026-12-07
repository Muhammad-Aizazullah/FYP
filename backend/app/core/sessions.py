import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user_session import UserSession


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session(
    db: Session,
    user_id: uuid.UUID,
    max_age_seconds: int | None = None,
) -> str:
    settings = get_settings()

    lifetime = settings.session_max_age if max_age_seconds is None else max_age_seconds

    token = secrets.token_urlsafe(32)

    user_session = UserSession(
        user_id=user_id,
        token_hash=hash_session_token(token),
        expires_at=datetime.now(UTC) + timedelta(seconds=lifetime),
    )

    db.add(user_session)
    db.flush()

    return token


def get_active_session(
    db: Session,
    token: str,
) -> UserSession | None:
    token_hash = hash_session_token(token)

    user_session = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash))

    if user_session is None:
        return None

    if user_session.revoked_at is not None:
        return None

    expires_at = user_session.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    if expires_at <= datetime.now(UTC):
        return None

    return user_session


def revoke_session(
    db: Session,
    token: str,
) -> bool:
    user_session = get_active_session(db, token)

    if user_session is None:
        return False

    user_session.revoked_at = datetime.now(UTC)
    db.flush()

    return True
