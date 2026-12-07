import pytest
from fastapi import HTTPException

from app.core.permissions import (
    ADMIN,
    MAIN_ADMIN,
    SECURITY_OPERATOR,
    can_manage_user,
    require_user_management_access,
    validate_invited_role,
)


def test_main_admin_can_access_user_management(test_environment):
    user = test_environment["users"]["main_admin"]

    require_user_management_access(user)


def test_admin_can_access_user_management(test_environment):
    user = test_environment["users"]["admin"]

    require_user_management_access(user)


def test_operator_cannot_access_user_management(test_environment):
    user = test_environment["users"]["operator"]

    with pytest.raises(HTTPException) as error:
        require_user_management_access(user)

    assert error.value.status_code == 403


def test_main_admin_can_invite_admin(test_environment):
    user = test_environment["users"]["main_admin"]

    validate_invited_role(user, ADMIN)


def test_main_admin_can_invite_operator(test_environment):
    user = test_environment["users"]["main_admin"]

    validate_invited_role(user, SECURITY_OPERATOR)


def test_admin_can_invite_operator(test_environment):
    user = test_environment["users"]["admin"]

    validate_invited_role(user, SECURITY_OPERATOR)


def test_admin_cannot_invite_admin(test_environment):
    user = test_environment["users"]["admin"]

    with pytest.raises(HTTPException) as error:
        validate_invited_role(user, ADMIN)

    assert error.value.status_code == 403


def test_main_admin_cannot_invite_main_admin(test_environment):
    user = test_environment["users"]["main_admin"]

    with pytest.raises(HTTPException) as error:
        validate_invited_role(user, MAIN_ADMIN)

    assert error.value.status_code == 400


def test_main_admin_can_manage_admin(test_environment):
    users = test_environment["users"]

    assert can_manage_user(
        users["main_admin"],
        users["admin"],
    )


def test_main_admin_can_manage_operator(test_environment):
    users = test_environment["users"]

    assert can_manage_user(
        users["main_admin"],
        users["operator"],
    )


def test_admin_can_manage_operator(test_environment):
    users = test_environment["users"]

    assert can_manage_user(
        users["admin"],
        users["operator"],
    )


def test_admin_cannot_manage_main_admin(test_environment):
    users = test_environment["users"]

    assert not can_manage_user(
        users["admin"],
        users["main_admin"],
    )


def test_admin_cannot_manage_another_admin(test_environment):
    users = test_environment["users"]

    another_admin = type(users["admin"])(
        full_name="Another Admin",
        email="another@example.com",
        password_hash="unused",
        role=ADMIN,
        is_active=True,
        is_verified=True,
    )

    assert not can_manage_user(
        users["admin"],
        another_admin,
    )


def test_user_cannot_manage_themselves(test_environment):
    user = test_environment["users"]["admin"]

    assert not can_manage_user(user, user)


def test_operator_cannot_manage_other_users(test_environment):
    users = test_environment["users"]

    assert not can_manage_user(
        users["operator"],
        users["admin"],
    )
