from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import select

from app.core.passwords import verify_password
from app.core.sessions import create_session
from app.models.password_reset_token import PasswordResetToken
from app.models.user_session import UserSession


def csrf_token(client):
    response = client.get("/api/auth/csrf")
    assert response.status_code == 200
    return response.json()["csrf_token"]


def request_reset(client, email, token):
    return client.post(
        "/api/auth/forgot-password",
        headers={"X-CSRF-Token": token},
        json={"email": email},
    )


def test_password_reset_sends_email_and_stores_only_token_hash(
    test_environment,
    monkeypatch,
):
    sent = {}
    monkeypatch.setattr(
        "app.api.v1.auth.get_settings",
        lambda: type("Settings", (), {"frontend_origin": "http://localhost:5173"})(),
    )
    monkeypatch.setattr(
        "app.api.v1.auth.send_password_reset_email",
        lambda **kwargs: sent.update(kwargs),
    )

    client = test_environment["client"]
    token = csrf_token(client)
    response = request_reset(client, "admin@example.com", token)

    assert response.status_code == 200
    assert "If an eligible account exists" in response.json()["message"]
    assert sent["recipient"] == "admin@example.com"
    reset_token = parse_qs(urlparse(sent["reset_url"]).query)["token"][0]
    assert len(reset_token) >= 32

    with test_environment["session_factory"]() as db:
        stored = db.scalar(select(PasswordResetToken))
        assert stored is not None
        assert stored.token_hash != reset_token
        assert stored.expires_at > datetime.now(UTC)


def test_password_reset_request_does_not_reveal_unknown_email(test_environment):
    client = test_environment["client"]
    token = csrf_token(client)

    known = request_reset(client, "admin@example.com", token)
    unknown = request_reset(client, "notfound@example.com", token)

    assert known.status_code == 200
    assert unknown.status_code == 200
    assert known.json() == unknown.json()


def test_password_reset_request_requires_csrf(test_environment):
    response = test_environment["client"].post(
        "/api/auth/forgot-password",
        json={"email": "admin@example.com"},
    )

    assert response.status_code == 403


def test_password_reset_email_failure_keeps_generic_response_and_rolls_back(
    test_environment,
    monkeypatch,
):
    def fail_email(**kwargs):
        raise RuntimeError("SMTP unavailable")

    monkeypatch.setattr("app.api.v1.auth.send_password_reset_email", fail_email)

    client = test_environment["client"]
    response = request_reset(client, "admin@example.com", csrf_token(client))

    assert response.status_code == 200

    with test_environment["session_factory"]() as db:
        assert db.scalar(select(PasswordResetToken)) is None


def test_password_reset_revokes_sessions_and_token_cannot_be_reused(
    test_environment,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.api.v1.auth.get_settings",
        lambda: type("Settings", (), {"frontend_origin": "http://localhost:5173"})(),
    )
    sent = {}
    monkeypatch.setattr(
        "app.api.v1.auth.send_password_reset_email",
        lambda **kwargs: sent.update(kwargs),
    )

    user = test_environment["users"]["admin"]
    with test_environment["session_factory"]() as db:
        create_session(db, user.id)
        db.commit()

    client = test_environment["client"]
    csrf = csrf_token(client)
    request_response = request_reset(client, "admin@example.com", csrf)
    assert request_response.status_code == 200
    raw_token = parse_qs(urlparse(sent["reset_url"]).query)["token"][0]

    reset_response = client.post(
        "/api/auth/reset-password",
        headers={"X-CSRF-Token": csrf},
        json={"token": raw_token, "new_password": "ChangedPassword789!"},
    )

    assert reset_response.status_code == 200

    with test_environment["session_factory"]() as db:
        db.refresh(user)
        sessions = db.scalars(
            select(UserSession).where(UserSession.user_id == user.id)
        ).all()
        reset_records = db.scalars(
            select(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
        ).all()

        assert verify_password("ChangedPassword789!", user.password_hash)
        assert sessions
        assert all(session.revoked_at is not None for session in sessions)
        assert reset_records
        assert all(record.used_at is not None for record in reset_records)

    reused_response = client.post(
        "/api/auth/reset-password",
        headers={"X-CSRF-Token": csrf},
        json={"token": raw_token, "new_password": "AnotherPassword789!"},
    )
    assert reused_response.status_code == 400


def test_password_reset_rejects_expired_token(test_environment):
    from app.core.passwords import hash_password
    import hashlib
    import secrets

    user = test_environment["users"]["admin"]
    raw_token = secrets.token_urlsafe(32)

    with test_environment["session_factory"]() as db:
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
                expires_at=datetime.now(UTC) - timedelta(minutes=1),
            )
        )
        db.commit()

    client = test_environment["client"]
    response = client.post(
        "/api/auth/reset-password",
        headers={"X-CSRF-Token": csrf_token(client)},
        json={"token": raw_token, "new_password": "ChangedPassword789!"},
    )

    assert response.status_code == 400
    assert hash_password is not None


def test_password_reset_rejects_weak_password(test_environment):
    client = test_environment["client"]
    response = client.post(
        "/api/auth/reset-password",
        headers={"X-CSRF-Token": csrf_token(client)},
        json={"token": "a" * 40, "new_password": "weak"},
    )

    assert response.status_code == 422
