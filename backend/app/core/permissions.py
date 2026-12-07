from fastapi import HTTPException, status

from app.models.user import User

MAIN_ADMIN = "main_admin"
ADMIN = "admin"
SECURITY_OPERATOR = "security_operator"

VALID_ROLES = {
    MAIN_ADMIN,
    ADMIN,
    SECURITY_OPERATOR,
}


def require_user_management_access(user: User) -> None:
    if user.role not in {MAIN_ADMIN, ADMIN}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to manage users.",
        )


def validate_invited_role(actor: User, target_role: str) -> None:
    require_user_management_access(actor)

    if target_role not in VALID_ROLES - {MAIN_ADMIN}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid invitation role.",
        )

    if actor.role == ADMIN and target_role != SECURITY_OPERATOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admins can only invite Security Operators.",
        )


def can_manage_user(actor: User, target: User) -> bool:
    if actor.id == target.id or target.role == MAIN_ADMIN:
        return False

    if actor.role == MAIN_ADMIN:
        return True

    if actor.role == ADMIN:
        return target.role == SECURITY_OPERATOR

    return False
