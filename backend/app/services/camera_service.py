import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.camera import Camera
from app.models.camera_permission import CameraPermission
from app.models.user import User


def get_camera(db: Session, camera_id: uuid.UUID) -> Camera | None:
    return db.get(Camera, camera_id)


def get_accessible_cameras(db: Session, user: User) -> list[Camera]:
    if user.role in {"main_admin", "admin"}:
        query = select(Camera).order_by(Camera.created_at.desc())
    else:
        query = (
            select(Camera)
            .join(CameraPermission, CameraPermission.camera_id == Camera.id)
            .where(CameraPermission.user_id == user.id)
            .order_by(Camera.created_at.desc())
        )

    return list(db.scalars(query).all())


def user_can_access_camera(
    db: Session,
    user: User,
    camera_id: uuid.UUID,
) -> bool:
    if user.role in {"main_admin", "admin"}:
        return True

    permission = db.scalar(
        select(CameraPermission.id).where(
            CameraPermission.camera_id == camera_id,
            CameraPermission.user_id == user.id,
        )
    )

    return permission is not None


def replace_camera_operators(
    db: Session,
    camera: Camera,
    operator_ids: list[uuid.UUID],
) -> list[uuid.UUID]:
    if operator_ids:
        operators = list(
            db.scalars(
                select(User).where(
                    User.id.in_(operator_ids),
                    User.role == "security_operator",
                    User.is_active.is_(True),
                )
            ).all()
        )

        if len(operators) != len(operator_ids):
            raise ValueError(
                "One or more operators do not exist, are inactive, or have an invalid role."
            )

    db.execute(delete(CameraPermission).where(CameraPermission.camera_id == camera.id))

    permissions = [
        CameraPermission(
            camera_id=camera.id,
            user_id=operator_id,
        )
        for operator_id in operator_ids
    ]

    db.add_all(permissions)
    db.flush()

    return operator_ids


def get_camera_operator_ids(
    db: Session,
    camera_id: uuid.UUID,
) -> list[uuid.UUID]:
    return list(
        db.scalars(
            select(CameraPermission.user_id)
            .where(CameraPermission.camera_id == camera_id)
            .order_by(CameraPermission.created_at)
        ).all()
    )
