from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.core.invitations import create_invitation
from app.core.sessions import create_session, hash_session_token
from app.models.user import User
from app.models.user_invitation import UserInvitation
from app.models.user_session import UserSession


def login(client, email):
    csrf_response = client.get("/api/auth/csrf")
    assert csrf_response.status_code == 200

    token = csrf_response.json()["csrf_token"]

    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={
            "email": email,
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 200
    return token


@pytest.fixture
def development_settings(monkeypatch):
    monkeypatch.setattr(
        "app.api.v1.users.get_settings",
        lambda: SimpleNamespace(
            app_env="development",
            frontend_origin="http://localhost:5173",
        ),
    )


def create_invitation_through_api(client, csrf_token, role, email):
    return client.post(
        "/api/users/invitations",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "full_name": "Invited User",
            "email": email,
            "role": role,
        },
    )


def get_invitation_token(response):
    invitation_url = response.json()["invitation_url"]
    return parse_qs(urlparse(invitation_url).query)["token"][0]


def test_main_admin_can_list_all_users(test_environment):
    client = test_environment["client"]
    login(client, "mainadmin@example.com")

    response = client.get("/api/users")

    assert response.status_code == 200
    assert len(response.json()) == 3


def test_admin_can_list_security_operators_only(test_environment):
    client = test_environment["client"]
    login(client, "admin@example.com")

    response = client.get("/api/users")

    assert response.status_code == 200
    assert all(user["role"] == "security_operator" for user in response.json())


def test_operator_cannot_list_users(test_environment):
    client = test_environment["client"]
    login(client, "operator@example.com")

    response = client.get("/api/users")

    assert response.status_code == 403


def test_main_admin_can_invite_admin(
    test_environment,
    development_settings,
):
    client = test_environment["client"]
    token = login(client, "mainadmin@example.com")

    response = create_invitation_through_api(
        client,
        token,
        "admin",
        "newadmin@example.com",
    )

    assert response.status_code == 201
    assert response.json()["invitation_url"]
    assert response.json()["expires_at"]


def test_main_admin_can_invite_operator(
    test_environment,
    development_settings,
):
    client = test_environment["client"]
    token = login(client, "mainadmin@example.com")

    response = create_invitation_through_api(
        client,
        token,
        "security_operator",
        "newoperator@example.com",
    )

    assert response.status_code == 201


def test_admin_can_invite_operator(
    test_environment,
    development_settings,
):
    client = test_environment["client"]
    token = login(client, "admin@example.com")

    response = create_invitation_through_api(
        client,
        token,
        "security_operator",
        "newoperator@example.com",
    )

    assert response.status_code == 201


def test_admin_cannot_invite_another_admin(
    test_environment,
    development_settings,
):
    client = test_environment["client"]
    token = login(client, "admin@example.com")

    response = create_invitation_through_api(
        client,
        token,
        "admin",
        "anotheradmin@example.com",
    )

    assert response.status_code == 403


def test_operator_cannot_create_invitation(
    test_environment,
    development_settings,
):
    client = test_environment["client"]
    token = login(client, "operator@example.com")

    response = create_invitation_through_api(
        client,
        token,
        "security_operator",
        "newoperator@example.com",
    )

    assert response.status_code == 403


def test_invitation_requires_csrf(
    test_environment,
    development_settings,
):
    client = test_environment["client"]
    login(client, "mainadmin@example.com")

    response = client.post(
        "/api/users/invitations",
        json={
            "full_name": "New Operator",
            "email": "newoperator@example.com",
            "role": "security_operator",
        },
    )

    assert response.status_code == 403


def test_invitation_can_be_accepted(
    test_environment,
    development_settings,
):
    client = test_environment["client"]
    csrf_token = login(client, "mainadmin@example.com")

    invitation_response = create_invitation_through_api(
        client,
        csrf_token,
        "security_operator",
        "accepted@example.com",
    )

    assert invitation_response.status_code == 201

    invitation_token = get_invitation_token(invitation_response)

    response = client.post(
        "/api/users/accept-invitation",
        json={
            "token": invitation_token,
            "password": "NewPassword123!",
        },
    )

    assert response.status_code == 200
    assert response.json()["email"] == "accepted@example.com"
    assert response.json()["role"] == "security_operator"
    assert response.json()["is_verified"] is True


def test_invitation_cannot_be_reused(
    test_environment,
    development_settings,
):
    client = test_environment["client"]
    csrf_token = login(client, "mainadmin@example.com")

    invitation_response = create_invitation_through_api(
        client,
        csrf_token,
        "security_operator",
        "reused@example.com",
    )

    invitation_token = get_invitation_token(invitation_response)

    payload = {
        "token": invitation_token,
        "password": "NewPassword123!",
    }

    first_response = client.post(
        "/api/users/accept-invitation",
        json=payload,
    )

    second_response = client.post(
        "/api/users/accept-invitation",
        json=payload,
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 400


def test_expired_invitation_is_rejected(
    test_environment,
):
    db = test_environment["session_factory"]()
    main_admin = test_environment["users"]["main_admin"]

    invitation, token = create_invitation(
        db=db,
        full_name="Expired User",
        email="expired@example.com",
        role="security_operator",
        created_by=main_admin,
    )

    invitation.expires_at = datetime.now(UTC) - timedelta(hours=1)
    db.commit()
    db.close()

    client = test_environment["client"]

    response = client.post(
        "/api/users/accept-invitation",
        json={
            "token": token,
            "password": "NewPassword123!",
        },
    )

    assert response.status_code == 400


def test_duplicate_pending_invitation_is_rejected(
    test_environment,
    development_settings,
):
    client = test_environment["client"]
    csrf_token = login(client, "mainadmin@example.com")

    first_response = create_invitation_through_api(
        client,
        csrf_token,
        "security_operator",
        "duplicate@example.com",
    )

    second_response = create_invitation_through_api(
        client,
        csrf_token,
        "security_operator",
        "duplicate@example.com",
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_user_deactivation_revokes_active_sessions(
    test_environment,
):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")

    operator = test_environment["users"]["operator"]

    db = test_environment["session_factory"]()

    create_session(db, operator.id)
    db.commit()

    response = client.patch(
        f"/api/users/{operator.id}/status",
        headers={"X-CSRF-Token": csrf_token},
        json={"is_active": False},
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False

    sessions = db.scalars(select(UserSession).where(UserSession.user_id == operator.id)).all()

    assert sessions
    assert all(session.revoked_at is not None for session in sessions)

    db.close()


def test_user_status_update_requires_csrf(test_environment):
    client = test_environment["client"]
    login(client, "admin@example.com")

    operator = test_environment["users"]["operator"]

    response = client.patch(
        f"/api/users/{operator.id}/status",
        json={"is_active": False},
    )

    assert response.status_code == 403


def test_admin_cannot_deactivate_another_admin(
    test_environment,
):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")

    main_admin = test_environment["users"]["main_admin"]

    response = client.patch(
        f"/api/users/{main_admin.id}/status",
        headers={"X-CSRF-Token": csrf_token},
        json={"is_active": False},
    )

    assert response.status_code == 404


def test_admin_cannot_deactivate_another_admin_account(
    test_environment,
):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")

    db = test_environment["session_factory"]()

    another_admin = User(
        full_name="Another Admin",
        email="anotheradmin@example.com",
        password_hash="unused",
        role="admin",
        is_active=True,
        is_verified=True,
    )

    db.add(another_admin)
    db.commit()
    db.refresh(another_admin)

    response = client.patch(
        f"/api/users/{another_admin.id}/status",
        headers={"X-CSRF-Token": csrf_token},
        json={"is_active": False},
    )

    assert response.status_code == 404

    db.close()


@pytest.fixture
def production_settings(monkeypatch):
    monkeypatch.setattr(
        "app.api.v1.users.get_settings",
        lambda: SimpleNamespace(
            app_env="production",
            frontend_origin="https://eyesecure.example",
        ),
    )


def test_production_invitation_is_sent_by_email_without_exposing_token(
    test_environment,
    production_settings,
    monkeypatch,
):
    sent = {}

    def capture_email(**kwargs):
        sent.update(kwargs)

    monkeypatch.setattr("app.api.v1.users.send_invitation_email", capture_email)

    client = test_environment["client"]
    csrf_token = login(client, "mainadmin@example.com")

    response = create_invitation_through_api(
        client,
        csrf_token,
        "security_operator",
        "emailed@example.com",
    )

    assert response.status_code == 201
    assert response.json()["invitation_url"] is None
    assert sent["recipient"] == "emailed@example.com"
    assert sent["invitation_url"].startswith(
        "https://eyesecure.example/accept-invitation?token="
    )


def test_failed_invitation_email_rolls_back_pending_invitation(
    test_environment,
    production_settings,
    monkeypatch,
):
    def fail_email(**kwargs):
        raise RuntimeError("SMTP unavailable")

    monkeypatch.setattr("app.api.v1.users.send_invitation_email", fail_email)

    client = test_environment["client"]
    csrf_token = login(client, "mainadmin@example.com")

    response = create_invitation_through_api(
        client,
        csrf_token,
        "security_operator",
        "emailfailure@example.com",
    )

    assert response.status_code == 503

    with test_environment["session_factory"]() as db:
        invitation = db.scalar(
            select(UserInvitation).where(
                UserInvitation.email == "emailfailure@example.com"
            )
        )
        assert invitation is None


def test_password_change_rotates_sessions_and_keeps_current_session_active(
    test_environment,
):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")
    settings = get_settings()
    user = test_environment["users"]["admin"]

    with test_environment["session_factory"]() as db:
        previous_device_token = create_session(db, user.id)
        db.commit()

    response = client.post(
        "/api/auth/change-password",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "current_password": "TestPassword123!",
            "new_password": "NewSecurePassword456!",
        },
    )

    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 200

    current_token = client.cookies.get(settings.session_cookie_name)

    with test_environment["session_factory"]() as db:
        sessions = db.scalars(
            select(UserSession).where(UserSession.user_id == user.id)
        ).all()
        active_sessions = [session for session in sessions if session.revoked_at is None]

        assert len(active_sessions) == 1
        assert active_sessions[0].token_hash == hash_session_token(current_token)
        assert all(
            session.revoked_at is not None
            for session in sessions
            if session.token_hash != hash_session_token(current_token)
        )
        assert any(
            session.token_hash == hash_session_token(previous_device_token)
            for session in sessions
        )


def test_password_change_rejects_incorrect_current_password(test_environment):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")

    response = client.post(
        "/api/auth/change-password",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "current_password": "WrongPassword123!",
            "new_password": "NewSecurePassword456!",
        },
    )

    assert response.status_code == 400
    assert client.get("/api/auth/me").status_code == 200


def test_password_change_rejects_weak_new_password(test_environment):
    client = test_environment["client"]
    csrf_token = login(client, "admin@example.com")

    response = client.post(
        "/api/auth/change-password",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "current_password": "TestPassword123!",
            "new_password": "weak",
        },
    )

    assert response.status_code == 422
    assert client.get("/api/auth/me").status_code == 200


def test_password_change_requires_csrf(test_environment):
    client = test_environment["client"]
    login(client, "admin@example.com")

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "TestPassword123!",
            "new_password": "NewSecurePassword456!",
        },
    )

    assert response.status_code == 403


def test_development_invitation_sends_email_when_smtp_is_configured(
    test_environment,
    monkeypatch,
):
    sent = {}
    settings = SimpleNamespace(
        app_env="development",
        frontend_origin="http://localhost:8000",
        smtp_host="smtp.example.com",
        smtp_from_email="noreply@example.com",
    )

    monkeypatch.setattr("app.api.v1.users.get_settings", lambda: settings)
    monkeypatch.setattr(
        "app.api.v1.users.send_invitation_email",
        lambda **kwargs: sent.update(kwargs),
    )

    client = test_environment["client"]
    csrf_token = login(client, "mainadmin@example.com")
    response = create_invitation_through_api(
        client,
        csrf_token,
        "security_operator",
        "localemailed@example.com",
    )

    assert response.status_code == 201
    assert response.json()["invitation_url"] is None
    assert sent["recipient"] == "localemailed@example.com"
    assert sent["invitation_url"].startswith(
        "http://localhost:8000/accept-invitation?token="
    )
