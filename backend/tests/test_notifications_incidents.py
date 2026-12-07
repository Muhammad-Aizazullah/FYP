import uuid

from sqlalchemy import select

from app.models.camera import Camera
from app.models.camera_permission import CameraPermission
from app.models.incident import Incident
from app.models.notification import Notification
from app.models.user import User
from app.services.incident_service import (
    create_storage_incident,
    get_active_incidents,
    resolve_storage_incident,
)
from app.services.notification_service import (
    create_notification,
    get_incident_recipients,
    get_unread_count,
    get_user_notifications,
    mark_all_notifications_as_read,
    mark_notification_as_read,
    notify_users,
)


def create_camera(db, creator):
    camera = Camera(
        name="Inventory Camera",
        location="Inventory Room",
        description="Test camera",
        stream_type="rtsp",
        stream_url="rtsp://127.0.0.1:8554/test",
        is_active=True,
        created_by=creator.id,
    )
    db.add(camera)
    db.commit()
    db.refresh(camera)
    return camera


def test_incident_recipients_are_permission_aware(test_environment):
    db = test_environment["session_factory"]()
    users = test_environment["users"]

    camera = create_camera(db, users["main_admin"])

    permission = CameraPermission(
        camera_id=camera.id,
        user_id=users["operator"].id,
    )
    db.add(permission)

    unassigned_operator = User(
        full_name="Unassigned Operator",
        email="unassigned@example.com",
        password_hash=users["operator"].password_hash,
        role="security_operator",
        is_active=True,
        is_verified=True,
    )
    db.add(unassigned_operator)
    db.commit()

    recipients = get_incident_recipients(db, camera.id)
    recipient_ids = {user.id for user in recipients}

    assert users["main_admin"].id in recipient_ids
    assert users["admin"].id in recipient_ids
    assert users["operator"].id in recipient_ids
    assert unassigned_operator.id not in recipient_ids

    db.close()


def test_create_notification_and_unread_count(test_environment):
    db = test_environment["session_factory"]()
    user = test_environment["users"]["admin"]

    notification = create_notification(
        db=db,
        user_id=user.id,
        notification_type="test",
        title="Test notification",
        message="This is a test notification.",
    )
    db.commit()

    assert notification.id is not None
    assert get_unread_count(db, user.id) == 1

    notifications = get_user_notifications(
        db=db,
        user_id=user.id,
    )

    assert len(notifications) == 1
    assert notifications[0].title == "Test notification"

    db.close()


def test_notifications_are_isolated_between_users(test_environment):
    db = test_environment["session_factory"]()
    users = test_environment["users"]

    create_notification(
        db=db,
        user_id=users["admin"].id,
        notification_type="test",
        title="Admin notification",
        message="Admin only.",
    )
    db.commit()

    admin_notifications = get_user_notifications(
        db,
        users["admin"].id,
    )
    operator_notifications = get_user_notifications(
        db,
        users["operator"].id,
    )

    assert len(admin_notifications) == 1
    assert len(operator_notifications) == 0

    db.close()


def test_mark_notification_as_read(test_environment):
    db = test_environment["session_factory"]()
    user = test_environment["users"]["admin"]

    notification = create_notification(
        db=db,
        user_id=user.id,
        notification_type="test",
        title="Read test",
        message="Test message.",
    )
    db.commit()

    result = mark_notification_as_read(
        db=db,
        notification_id=notification.id,
        user_id=user.id,
    )
    db.commit()

    assert result is not None
    assert result.is_read is True
    assert result.read_at is not None
    assert get_unread_count(db, user.id) == 0

    db.close()


def test_user_cannot_mark_another_users_notification_as_read(test_environment):
    db = test_environment["session_factory"]()
    users = test_environment["users"]

    notification = create_notification(
        db=db,
        user_id=users["admin"].id,
        notification_type="test",
        title="Private notification",
        message="Admin only.",
    )
    db.commit()

    result = mark_notification_as_read(
        db=db,
        notification_id=notification.id,
        user_id=users["operator"].id,
    )

    assert result is None
    assert notification.is_read is False

    db.close()


def test_mark_all_notifications_as_read(test_environment):
    db = test_environment["session_factory"]()
    user = test_environment["users"]["admin"]

    for index in range(3):
        create_notification(
            db=db,
            user_id=user.id,
            notification_type="test",
            title=f"Notification {index}",
            message="Test message.",
        )

    db.commit()

    count = mark_all_notifications_as_read(db, user.id)
    db.commit()

    assert count == 3
    assert get_unread_count(db, user.id) == 0

    db.close()


def test_notify_users_does_not_create_duplicate_user_notifications(
    test_environment,
):
    db = test_environment["session_factory"]()
    user = test_environment["users"]["admin"]

    notifications = notify_users(
        db=db,
        users=[user, user],
        notification_type="test",
        title="Duplicate test",
        message="One notification per user.",
    )
    db.commit()

    assert len(notifications) == 1

    saved_notifications = db.scalars(
        select(Notification).where(Notification.user_id == user.id)
    ).all()

    assert len(saved_notifications) == 1

    db.close()


def test_create_storage_incident_and_prevent_duplicates(test_environment):
    db = test_environment["session_factory"]()
    users = test_environment["users"]

    camera = create_camera(db, users["main_admin"])

    db.add(
        CameraPermission(
            camera_id=camera.id,
            user_id=users["operator"].id,
        )
    )
    db.commit()

    first_incident, created = create_storage_incident(
        db=db,
        camera_id=camera.id,
        camera_name=camera.name,
    )
    db.commit()

    assert created is True
    assert first_incident.status == "active"

    second_incident, created_again = create_storage_incident(
        db=db,
        camera_id=camera.id,
        camera_name=camera.name,
    )
    db.commit()

    assert created_again is False
    assert second_incident.id == first_incident.id

    incidents = db.scalars(select(Incident).where(Incident.camera_id == camera.id)).all()

    assert len(incidents) == 1

    notifications = db.scalars(
        select(Notification).where(Notification.related_entity_id == str(first_incident.id))
    ).all()

    assert len(notifications) == 3

    db.close()


def test_storage_incident_notifies_only_authorized_operators(test_environment):
    db = test_environment["session_factory"]()
    users = test_environment["users"]

    camera = create_camera(db, users["main_admin"])

    unassigned_operator = User(
        full_name="Unassigned Operator",
        email="unassigned2@example.com",
        password_hash=users["operator"].password_hash,
        role="security_operator",
        is_active=True,
        is_verified=True,
    )
    db.add(unassigned_operator)

    db.add(
        CameraPermission(
            camera_id=camera.id,
            user_id=users["operator"].id,
        )
    )
    db.commit()

    incident, created = create_storage_incident(
        db=db,
        camera_id=camera.id,
        camera_name=camera.name,
    )
    db.commit()

    assert created is True

    notified_user_ids = {
        notification.user_id
        for notification in db.scalars(
            select(Notification).where(Notification.related_entity_id == str(incident.id))
        ).all()
    }

    assert users["main_admin"].id in notified_user_ids
    assert users["admin"].id in notified_user_ids
    assert users["operator"].id in notified_user_ids
    assert unassigned_operator.id not in notified_user_ids

    db.close()


def test_resolve_storage_incident_and_notify_recipients(test_environment):
    db = test_environment["session_factory"]()
    users = test_environment["users"]

    camera = create_camera(db, users["main_admin"])

    db.add(
        CameraPermission(
            camera_id=camera.id,
            user_id=users["operator"].id,
        )
    )
    db.commit()

    incident, created = create_storage_incident(
        db=db,
        camera_id=camera.id,
        camera_name=camera.name,
    )
    db.commit()

    assert created is True

    resolved_incident = resolve_storage_incident(db, camera.id)
    db.commit()

    assert resolved_incident is not None
    assert resolved_incident.status == "resolved"
    assert resolved_incident.active_key is None
    assert resolved_incident.resolved_at is not None

    notifications = db.scalars(
        select(Notification).where(Notification.related_entity_id == str(incident.id))
    ).all()

    assert len(notifications) == 6

    resolution_notifications = [
        notification
        for notification in notifications
        if notification.notification_type == "storage_resolved"
    ]

    assert len(resolution_notifications) == 3
    assert all(
        "not been restarted automatically" in notification.message
        for notification in resolution_notifications
    )

    db.close()


def test_resolving_nonexistent_incident_returns_none(test_environment):
    db = test_environment["session_factory"]()

    result = resolve_storage_incident(
        db=db,
        camera_id=uuid.uuid4(),
    )

    assert result is None

    db.close()


def test_get_active_incidents_filters_by_camera(test_environment):
    db = test_environment["session_factory"]()
    users = test_environment["users"]

    first_camera = create_camera(db, users["main_admin"])

    second_camera = Camera(
        name="Entrance Camera",
        location="Entrance",
        description="Second test camera",
        stream_type="rtsp",
        stream_url="rtsp://127.0.0.1:8554/second",
        is_active=True,
        created_by=users["main_admin"].id,
    )
    db.add(second_camera)
    db.commit()
    db.refresh(second_camera)

    create_storage_incident(
        db,
        first_camera.id,
        first_camera.name,
    )
    create_storage_incident(
        db,
        second_camera.id,
        second_camera.name,
    )
    db.commit()

    all_incidents = get_active_incidents(db)
    first_camera_incidents = get_active_incidents(
        db,
        camera_id=first_camera.id,
    )

    assert len(all_incidents) == 2
    assert len(first_camera_incidents) == 1
    assert first_camera_incidents[0].camera_id == first_camera.id

    db.close()
