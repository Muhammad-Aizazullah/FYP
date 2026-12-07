from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.login_rate_limit import (
    MAX_FAILED_ATTEMPTS,
    build_login_rate_limit_key,
    clear_login_rate_limit,
    get_lockout_seconds,
    record_failed_attempt,
)
from app.db.base import Base
from app.models.login_rate_limit import LoginRateLimit


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()

    yield session

    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_rate_limit_key_is_hashed():
    key = build_login_rate_limit_key(
        "ADMIN@example.com",
        "127.0.0.1",
    )

    assert len(key) == 64
    assert key != "ADMIN@example.com|127.0.0.1"


def test_email_normalization_produces_same_key():
    first = build_login_rate_limit_key(
        "ADMIN@example.com",
        "127.0.0.1",
    )

    second = build_login_rate_limit_key(
        "admin@example.com",
        "127.0.0.1",
    )

    assert first == second


def test_different_ips_produce_different_keys():
    first = build_login_rate_limit_key(
        "admin@example.com",
        "127.0.0.1",
    )

    second = build_login_rate_limit_key(
        "admin@example.com",
        "127.0.0.2",
    )

    assert first != second


def test_failed_attempts_create_lockout(db):
    key = build_login_rate_limit_key(
        "admin@example.com",
        "127.0.0.1",
    )

    for attempt in range(MAX_FAILED_ATTEMPTS):
        remaining = record_failed_attempt(db, key)

        if attempt < MAX_FAILED_ATTEMPTS - 1:
            assert remaining is None

    assert get_lockout_seconds(db, key) is not None

    record = db.get(LoginRateLimit, key)

    assert record is not None
    assert record.failed_attempts == MAX_FAILED_ATTEMPTS


def test_attempt_window_resets_after_expiration(db):
    key = build_login_rate_limit_key(
        "admin@example.com",
        "127.0.0.1",
    )

    for _ in range(3):
        record_failed_attempt(db, key)

    record = db.get(LoginRateLimit, key)

    assert record is not None

    record.window_started_at = datetime.now(UTC) - timedelta(minutes=16)
    db.flush()

    record_failed_attempt(db, key)

    db.refresh(record)

    assert record.failed_attempts == 1
    assert record.locked_until is None


def test_successful_login_reset_removes_rate_limit(db):
    key = build_login_rate_limit_key(
        "admin@example.com",
        "127.0.0.1",
    )

    record_failed_attempt(db, key)

    clear_login_rate_limit(db, key)

    assert db.get(LoginRateLimit, key) is None


def test_lockout_is_not_active_after_expiration(db):
    key = build_login_rate_limit_key(
        "admin@example.com",
        "127.0.0.1",
    )

    for _ in range(MAX_FAILED_ATTEMPTS):
        record_failed_attempt(db, key)

    record = db.get(LoginRateLimit, key)

    assert record is not None

    record.locked_until = datetime.now(UTC) - timedelta(seconds=1)
    db.flush()

    assert get_lockout_seconds(db, key) is None
