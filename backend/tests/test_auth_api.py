import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings
from app.core.passwords import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User


@pytest.fixture
def client():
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

    db = TestingSessionLocal()

    user = User(
        full_name="Test Admin",
        email="admin@example.com",
        password_hash=hash_password("TestPassword123!"),
        role="admin",
        is_active=True,
        is_verified=True,
    )

    db.add(user)
    db.commit()
    db.close()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def get_csrf_token(client):
    response = client.get("/api/auth/csrf")

    assert response.status_code == 200

    return response.json()["csrf_token"]


def test_csrf_endpoint_issues_signed_token(client):
    settings = get_settings()

    response = client.get("/api/auth/csrf")

    assert response.status_code == 200

    token = response.json()["csrf_token"]

    assert client.cookies.get(settings.csrf_cookie_name) == token

    cookie_header = response.headers["set-cookie"]

    assert settings.csrf_cookie_name in cookie_header
    assert "httponly" not in cookie_header.lower()


def test_login_without_csrf_is_rejected(client):
    response = client.post(
        "/api/auth/login",
        json={
            "email": "admin@example.com",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 403


def test_login_with_invalid_csrf_is_rejected(client):
    settings = get_settings()

    client.get("/api/auth/csrf")
    client.cookies.set(settings.csrf_cookie_name, "invalid-token")

    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": "invalid-token"},
        json={
            "email": "admin@example.com",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 403


def test_login_with_wrong_origin_is_rejected(client):
    token = get_csrf_token(client)

    response = client.post(
        "/api/auth/login",
        headers={
            "X-CSRF-Token": token,
            "Origin": "https://example.invalid",
        },
        json={
            "email": "admin@example.com",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 403


def test_login_with_invalid_credentials_is_rejected(client):
    token = get_csrf_token(client)

    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={
            "email": "admin@example.com",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401


def test_authenticated_user_can_login_access_profile_and_logout(client):
    settings = get_settings()
    token = get_csrf_token(client)

    login_response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={
            "email": "admin@example.com",
            "password": "TestPassword123!",
        },
    )

    assert login_response.status_code == 200
    assert login_response.json()["email"] == "admin@example.com"

    session_cookie = client.cookies.get(settings.session_cookie_name)

    assert session_cookie is not None

    cookie_headers = login_response.headers.get_list("set-cookie")

    assert any(
        settings.session_cookie_name in cookie and "httponly" in cookie.lower()
        for cookie in cookie_headers
    )

    profile_response = client.get("/api/auth/me")

    assert profile_response.status_code == 200
    assert profile_response.json()["email"] == "admin@example.com"

    logout_response = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": token},
    )

    assert logout_response.status_code == 200
    assert logout_response.json()["message"] == "Logged out successfully."

    profile_after_logout = client.get("/api/auth/me")

    assert profile_after_logout.status_code == 401


def test_profile_without_authentication_is_rejected(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401


def test_login_with_mismatched_csrf_header_is_rejected(client):
    settings = get_settings()
    token = get_csrf_token(client)

    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": "different-token"},
        json={
            "email": "admin@example.com",
            "password": "TestPassword123!",
        },
    )

    assert client.cookies.get(settings.csrf_cookie_name) == token
    assert response.status_code == 403


def test_logout_with_wrong_origin_is_rejected(client):
    token = get_csrf_token(client)

    login_response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={
            "email": "admin@example.com",
            "password": "TestPassword123!",
        },
    )

    assert login_response.status_code == 200

    response = client.post(
        "/api/auth/logout",
        headers={
            "X-CSRF-Token": token,
            "Origin": "https://example.invalid",
        },
    )

    assert response.status_code == 403

    profile_response = client.get("/api/auth/me")

    assert profile_response.status_code == 200


def test_logout_clears_both_authentication_cookies(client):
    settings = get_settings()
    token = get_csrf_token(client)

    login_response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={
            "email": "admin@example.com",
            "password": "TestPassword123!",
        },
    )

    assert login_response.status_code == 200

    logout_response = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": token},
    )

    assert logout_response.status_code == 200

    cookie_headers = logout_response.headers.get_list("set-cookie")

    assert any(
        settings.session_cookie_name in cookie and "max-age=0" in cookie.lower()
        for cookie in cookie_headers
    )

    assert any(
        settings.csrf_cookie_name in cookie and "max-age=0" in cookie.lower()
        for cookie in cookie_headers
    )


def test_login_is_rate_limited_after_five_failed_attempts(client):
    token = get_csrf_token(client)

    for _ in range(5):
        response = client.post(
            "/api/auth/login",
            headers={"X-CSRF-Token": token},
            json={
                "email": "admin@example.com",
                "password": "WrongPassword123!",
            },
        )

        assert response.status_code == 401

    blocked_response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={
            "email": "admin@example.com",
            "password": "TestPassword123!",
        },
    )

    assert blocked_response.status_code == 429
    assert "Retry-After" in blocked_response.headers
