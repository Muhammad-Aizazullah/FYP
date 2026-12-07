from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from pydantic import EmailStr, TypeAdapter, ValidationError

from app.core.password_policy import validate_password
from app.core.passwords import hash_password
from app.models.user import User


_EMAIL_ADAPTER = TypeAdapter(EmailStr)
_BOOTSTRAP_LOCK_ID = 731904218


def create_initial_main_admin(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
) -> User:
    full_name = full_name.strip()
    email = email.strip().lower()

    if not 2 <= len(full_name) <= 150:
        raise ValueError("Full name must contain between 2 and 150 characters.")

    try:
        email = str(_EMAIL_ADAPTER.validate_python(email))
    except ValidationError as exc:
        raise ValueError("Enter a valid email address.") from exc

    password_errors = validate_password(password)
    if password_errors:
        raise ValueError(" ".join(password_errors))

    try:
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            db.execute(
                text("SELECT pg_advisory_xact_lock(:lock_id)"),
                {"lock_id": _BOOTSTRAP_LOCK_ID},
            )

        existing_users = db.scalar(select(func.count()).select_from(User)) or 0
        if existing_users:
            raise RuntimeError(
                "Bootstrap refused because users already exist. "
                "Use the normal user-management process instead."
            )

        user = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="main_admin",
            is_active=True,
            is_verified=True,
        )
        db.add(user)
        db.flush()
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise
