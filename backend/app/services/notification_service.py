from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.camera_permission import CameraPermission
from app.models.notification import Notification
from app.models.user import User


def get_incident_recipients(db: Session, camera_id: UUID) -> list[User]:
    managers = db.scalars(
        select(User).where(
            User.role.in_(["main_admin", "admin"]),
            User.is_active.is_(True),
            User.is_verified.is_(True),
        )
    ).all()

    operators = db.scalars(
        select(User)
        .join(CameraPermission, CameraPermission.user_id == User.id)
        .where(
            CameraPermission.camera_id == camera_id,
            User.role == "security_operator",
            User.is_active.is_(True),
            User.is_verified.is_(True),
        )
    ).all()

    recipients = {user.id: user for user in [*managers, *operators]}
    return list(recipients.values())


def create_notification(
    db: Session,
    user_id: UUID,
    notification_type: str,
    title: str,
    message: str,
    related_entity_type: str | None = None,
    related_entity_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        notification_type=notification_type,
        title=title,
        message=message,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        details=details,
    )
    db.add(notification)
    db.flush()
    return notification


def notify_users(
    db: Session,
    users: list[User],
    notification_type: str,
    title: str,
    message: str,
    related_entity_type: str | None = None,
    related_entity_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> list[Notification]:
    notifications = []
    seen_user_ids: set[UUID] = set()

    for user in users:
        if user.id in seen_user_ids:
            continue

        seen_user_ids.add(user.id)
        notifications.append(
            create_notification(
                db=db,
                user_id=user.id,
                notification_type=notification_type,
                title=title,
                message=message,
                related_entity_type=related_entity_type,
                related_entity_id=related_entity_id,
                details=details,
            )
        )

    return notifications


def get_user_notifications(
    db: Session,
    user_id: UUID,
    limit: int = 50,
    offset: int = 0,
    unread_only: bool = False,
) -> list[Notification]:
    query = select(Notification).where(Notification.user_id == user_id)

    if unread_only:
        query = query.where(Notification.is_read.is_(False))

    query = query.order_by(Notification.created_at.desc())
    query = query.offset(max(0, offset)).limit(max(1, min(limit, 100)))

    return list(db.scalars(query).all())


def get_unread_count(db: Session, user_id: UUID) -> int:
    count = db.scalar(
        select(func.count(Notification.id)).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
    )
    return int(count or 0)


def mark_notification_as_read(
    db: Session,
    user_id: UUID,
    notification_id: UUID,
) -> Notification | None:
    notification = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
        )
    )

    if notification is None:
        return None

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = datetime.now(UTC)
        db.flush()

    return notification


def mark_all_notifications_as_read(
    db: Session,
    user_id: UUID,
) -> int:
    notifications = db.scalars(
        select(Notification).where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
        )
    ).all()

    read_at = datetime.now(UTC)

    for notification in notifications:
        notification.is_read = True
        notification.read_at = read_at

    db.flush()
    return len(notifications)
