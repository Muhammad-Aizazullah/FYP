import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from math import ceil

from sqlalchemy import and_, case, delete
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.login_rate_limit import LoginRateLimit

MAX_FAILED_ATTEMPTS = 5
WINDOW_MINUTES = 15
LOCKOUT_MINUTES = 15


def build_login_rate_limit_key(email: str, client_ip: str) -> str:
    settings = get_settings()

    if len(settings.app_secret_key) < 32 or settings.app_secret_key == "development-only-change-me":
        raise ValueError("A strong application secret key is required.")

    identifier = f"{email.strip().lower()}|{client_ip}"

    return hmac.new(
        settings.app_secret_key.encode("utf-8"),
        identifier.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def get_lockout_seconds(db: Session, key_hash: str) -> int | None:
    record = db.get(LoginRateLimit, key_hash)

    if record is None or record.locked_until is None:
        return None

    locked_until = record.locked_until

    if locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=UTC)

    remaining = (locked_until - datetime.now(UTC)).total_seconds()

    if remaining <= 0:
        return None

    return max(1, ceil(remaining))


def record_failed_attempt(db: Session, key_hash: str) -> int | None:
    now = datetime.now(UTC)
    window_cutoff = now - timedelta(minutes=WINDOW_MINUTES)
    lock_until = now + timedelta(minutes=LOCKOUT_MINUTES)

    within_window = LoginRateLimit.window_started_at > window_cutoff
    incremented_attempts = LoginRateLimit.failed_attempts + 1

    values = {
        "key_hash": key_hash,
        "failed_attempts": 1,
        "window_started_at": now,
        "locked_until": None,
        "updated_at": now,
    }

    updates = {
        "failed_attempts": case(
            (within_window, incremented_attempts),
            else_=1,
        ),
        "window_started_at": case(
            (within_window, LoginRateLimit.window_started_at),
            else_=now,
        ),
        "locked_until": case(
            (
                and_(
                    within_window,
                    incremented_attempts >= MAX_FAILED_ATTEMPTS,
                ),
                lock_until,
            ),
            (within_window, LoginRateLimit.locked_until),
            else_=None,
        ),
        "updated_at": now,
    }

    dialect = db.get_bind().dialect.name

    if dialect == "postgresql":
        statement = postgresql_insert(LoginRateLimit).values(**values)
    elif dialect == "sqlite":
        statement = sqlite_insert(LoginRateLimit).values(**values)
    else:
        raise NotImplementedError("Login rate limiting requires PostgreSQL or SQLite.")

    statement = statement.on_conflict_do_update(
        index_elements=[LoginRateLimit.key_hash],
        set_=updates,
    )

    db.execute(statement)
    db.flush()

    return get_lockout_seconds(db, key_hash)


def clear_login_rate_limit(db: Session, key_hash: str) -> None:
    db.execute(delete(LoginRateLimit).where(LoginRateLimit.key_hash == key_hash))
    db.flush()
