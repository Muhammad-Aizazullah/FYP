import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.bootstrap_admin import create_initial_main_admin
from app.core.passwords import verify_password
from app.db.base import Base
from app.models import User


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    with Session(engine) as db:
        yield db

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_create_initial_main_admin(db_session):
    user = create_initial_main_admin(
        db_session,
        full_name="  EyeSecure Owner  ",
        email="  OWNER@EXAMPLE.COM  ",
        password="StrongPassword123!",
    )

    assert user.full_name == "EyeSecure Owner"
    assert user.email == "owner@example.com"
    assert user.role == "main_admin"
    assert user.is_active is True
    assert user.is_verified is True
    assert verify_password("StrongPassword123!", user.password_hash)


def test_bootstrap_refuses_when_any_user_exists(db_session):
    db_session.add(
        User(
            full_name="Existing Operator",
            email="operator@example.com",
            password_hash="not-used",
            role="security_operator",
            is_active=True,
            is_verified=True,
        )
    )
    db_session.commit()

    with pytest.raises(RuntimeError, match="users already exist"):
        create_initial_main_admin(
            db_session,
            full_name="Another Owner",
            email="owner@example.com",
            password="StrongPassword123!",
        )

    assert db_session.scalar(select(User).where(User.role == "main_admin")) is None


def test_bootstrap_rejects_weak_password(db_session):
    with pytest.raises(ValueError, match="at least 8 characters"):
        create_initial_main_admin(
            db_session,
            full_name="EyeSecure Owner",
            email="owner@example.com",
            password="weak",
        )

    assert db_session.scalar(select(User)) is None


def test_bootstrap_rejects_invalid_email(db_session):
    with pytest.raises(ValueError, match="valid email"):
        create_initial_main_admin(
            db_session,
            full_name="EyeSecure Owner",
            email="not-an-email",
            password="StrongPassword123!",
        )

    assert db_session.scalar(select(User)) is None
