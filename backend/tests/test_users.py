from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import select

from app.core.invitations import create_invitation
from app.core.sessions import create_session
from app.models.user import User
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
