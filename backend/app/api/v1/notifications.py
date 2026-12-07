from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user, validate_csrf
from app.db.session import get_db
from app.models.user import User
from app.services.notification_service import (
    get_unread_count,
    get_user_notifications,
    mark_all_notifications_as_read,
    mark_notification_as_read,
)

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


def serialize_notification(notification):
    return {
        "id": str(notification.id),
        "type": notification.notification_type,
        "title": notification.title,
        "message": notification.message,
        "related_entity_type": notification.related_entity_type,
        "related_entity_id": (
            str(notification.related_entity_id) if notification.related_entity_id else None
        ),
        "details": notification.details,
        "is_read": notification.is_read,
        "created_at": notification.created_at,
        "read_at": notification.read_at,
    }


@router.get("")
def list_notifications(
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    unread_only: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    notifications = get_user_notifications(
        db=db,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
        unread_only=unread_only,
    )

    return {
        "items": [serialize_notification(item) for item in notifications],
        "limit": limit,
        "offset": offset,
    }


@router.get("/unread-count")
def unread_notification_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return {
        "unread_count": get_unread_count(
            db=db,
            user_id=current_user.id,
        )
    }


@router.patch("/{notification_id}/read")
def mark_one_notification_as_read(
    notification_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)

    try:
        notification_uuid = UUID(notification_id)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Notification not found.",
        )

    notification = mark_notification_as_read(
        db=db,
        notification_id=notification_uuid,
        user_id=current_user.id,
    )

    if not notification:
        raise HTTPException(
            status_code=404,
            detail="Notification not found.",
        )

    db.commit()

    return {
        "message": "Notification marked as read.",
        "notification": serialize_notification(notification),
    }


@router.post("/read-all")
def mark_all_as_read(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)

    updated_count = mark_all_notifications_as_read(
        db=db,
        user_id=current_user.id,
    )
    db.commit()

    return {
        "message": "All notifications marked as read.",
        "updated_count": updated_count,
    }
