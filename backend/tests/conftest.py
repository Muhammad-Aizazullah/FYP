import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.passwords import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User


@pytest.fixture
def test_environment():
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

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.state.audit_session_factory = TestingSessionLocal

    password_hash = hash_password("TestPassword123!")

    users = {
        "main_admin": User(
            full_name="Main Admin",
            email="mainadmin@example.com",
            password_hash=password_hash,
            role="main_admin",
            is_active=True,
            is_verified=True,
        ),
        "admin": User(
            full_name="Test Admin",
            email="admin@example.com",
            password_hash=password_hash,
            role="admin",
            is_active=True,
            is_verified=True,
        ),
        "operator": User(
            full_name="Test Operator",
            email="operator@example.com",
            password_hash=password_hash,
            role="security_operator",
            is_active=True,
            is_verified=True,
        ),
    }

    db = TestingSessionLocal()
    db.add_all(users.values())
    db.commit()

    for user in users.values():
        db.refresh(user)

    db.close()

    with TestClient(app) as client:
        yield {
            "client": client,
            "session_factory": TestingSessionLocal,
            "users": users,
        }

    app.dependency_overrides.clear()
    if hasattr(app.state, "audit_session_factory"):
        delattr(app.state, "audit_session_factory")
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
