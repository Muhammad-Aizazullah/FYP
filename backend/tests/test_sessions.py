import uuid

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.models
from app.core.sessions import (
    create_session,
    get_active_session,
    hash_session_token,
    revoke_session,
)
from app.db.base import Base
from app.models import User, UserSession


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)

    TestingSession = sessionmaker(bind=engine)

    with TestingSession() as session:
        user = User(
            full_name="Test User",
            email=f"{uuid.uuid4()}@example.com",
            password_hash="test_hash",
            role="security_operator",
        )

        session.add(user)
        session.flush()

        yield session

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_session_token_is_hashed():
    token = "test-session-token"

    hashed = hash_session_token(token)

    assert len(hashed) == 64
    assert hashed != token


def test_create_session(db):
    user = db.scalar(select(User))

    token = create_session(db, user.id)

    db.commit()

    assert token
    assert len(token) > 30

    stored_session = db.scalar(select(UserSession))

    assert stored_session is not None
    assert stored_session.token_hash == hash_session_token(token)
    assert stored_session.token_hash != token


def test_get_active_session(db):
    user = db.scalar(select(User))

    token = create_session(db, user.id)

    db.commit()

    user_session = get_active_session(db, token)

    assert user_session is not None
    assert user_session.user_id == user.id


def test_expired_session_is_rejected(db):
    user = db.scalar(select(User))

    token = create_session(db, user.id, max_age_seconds=-1)

    db.commit()

    assert get_active_session(db, token) is None


def test_revoke_session(db):
    user = db.scalar(select(User))

    token = create_session(db, user.id)

    db.commit()

    assert revoke_session(db, token) is True

    db.commit()

    assert get_active_session(db, token) is None


def test_unknown_token_is_rejected(db):
    assert get_active_session(db, "unknown-token") is None


def test_revoking_unknown_token_returns_false(db):
    assert revoke_session(db, "unknown-token") is False
