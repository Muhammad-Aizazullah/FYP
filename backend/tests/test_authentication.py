import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.models
from app.core.authentication import authenticate_user
from app.core.passwords import hash_password
from app.db.base import Base
from app.models import User


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    TestingSession = sessionmaker(bind=engine)

    with TestingSession() as session:
        user = User(
            full_name="Test User",
            email=f"{uuid.uuid4()}@example.com",
            password_hash=hash_password("SecurePass123!"),
            role="security_operator",
            is_active=True,
            is_verified=True,
        )

        session.add(user)
        session.flush()

        yield session, user

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_authenticate_valid_user(db):
    session, user = db

    result = authenticate_user(
        session,
        user.email,
        "SecurePass123!",
    )

    assert result is not None
    assert result.id == user.id


def test_reject_incorrect_password(db):
    session, user = db

    result = authenticate_user(
        session,
        user.email,
        "WrongPassword123!",
    )

    assert result is None


def test_reject_unknown_email(db):
    session, _ = db

    result = authenticate_user(
        session,
        "unknown@example.com",
        "SecurePass123!",
    )

    assert result is None


def test_reject_inactive_user(db):
    session, user = db
    user.is_active = False

    result = authenticate_user(
        session,
        user.email,
        "SecurePass123!",
    )

    assert result is None


def test_reject_unverified_user(db):
    session, user = db
    user.is_verified = False

    result = authenticate_user(
        session,
        user.email,
        "SecurePass123!",
    )

    assert result is None


def test_normalize_email(db):
    session, user = db

    result = authenticate_user(
        session,
        f"  {user.email.upper()}  ",
        "SecurePass123!",
    )

    assert result is not None
    assert result.id == user.id
