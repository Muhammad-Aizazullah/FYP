import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.passwords import hash_password
from app.models.user import User
from app.models.user_invitation import UserInvitation

INVITATION_VALIDITY_HOURS = 24


def hash_invitation_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_invitation(
    db: Session,
    full_name: str,
    email: str,
    role: str,
    created_by: User,
) -> tuple[UserInvitation, str]:
    normalized_email = email.strip().lower()

    existing_user = db.scalar(select(User).where(User.email == normalized_email))

    if existing_user is not None:
        raise ValueError("A user with this email already exists.")

    pending_invitation = db.scalar(
        select(UserInvitation).where(
            UserInvitation.email == normalized_email,
            UserInvitation.accepted_at.is_(None),
            UserInvitation.expires_at > datetime.now(UTC),
        )
    )

    if pending_invitation is not None:
        raise ValueError("A pending invitation already exists for this email.")

    token = secrets.token_urlsafe(32)

    invitation = UserInvitation(
        full_name=full_name.strip(),
        email=normalized_email,
        role=role,
        token_hash=hash_invitation_token(token),
        expires_at=datetime.now(UTC) + timedelta(hours=INVITATION_VALIDITY_HOURS),
        created_by=created_by.id,
    )

    db.add(invitation)
    db.flush()

    return invitation, token


def accept_invitation(
    db: Session,
    token: str,
    password: str,
) -> User:
    token_hash = hash_invitation_token(token)

    invitation = db.scalar(
        select(UserInvitation).where(UserInvitation.token_hash == token_hash).with_for_update()
    )

    if invitation is None:
        raise ValueError("Invitation is invalid or expired.")

    if invitation.accepted_at is not None:
        raise ValueError("This invitation has already been used.")

    expires_at = invitation.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    if expires_at <= datetime.now(UTC):
        raise ValueError("Invitation is invalid or expired.")

    existing_user = db.scalar(select(User).where(User.email == invitation.email))

    if existing_user is not None:
        raise ValueError("A user with this email already exists.")

    user = User(
        full_name=invitation.full_name,
        email=invitation.email,
        password_hash=hash_password(password),
        role=invitation.role,
        is_active=True,
        is_verified=True,
    )

    invitation.accepted_at = datetime.now(UTC)

    db.add(user)
    db.flush()

    return user
