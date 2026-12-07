from datetime import UTC, datetime, timedelta

from app.models.notification import Notification
from app.services.notification_service import create_notification


def login_as(client, user):
    csrf_response = client.get("/api/auth/csrf")
    assert csrf_response.status_code == 200

    token = csrf_response.json()["csrf_token"]

    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={
            "email": user.email,
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 200
    return token


def create_test_notifications(session_factory, user, count=3):
    with session_factory() as db:
        notifications = []

        for index in range(count):
            notification = create_notification(
                db=db,
                user_id=user.id,
                notification_type="test",
                title=f"Test Notification {index + 1}",
                message=f"Test message {index + 1}",
                details={"index": index + 1},
            )

            notification.created_at = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=index)

            notifications.append(notification)

        db.commit()

        return [notification.id for notification in notifications]


def test_unauthenticated_user_cannot_access_notifications(test_environment):
    client = test_environment["client"]

    response = client.get("/api/notifications")

    assert response.status_code == 401


def test_authenticated_user_can_list_notifications(test_environment):
    client = test_environment["client"]
    session_factory = test_environment["session_factory"]
    user = test_environment["users"]["admin"]

    create_test_notifications(session_factory, user)
    login_as(client, user)

    response = client.get("/api/notifications")

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 3
    assert data["limit"] == 30
    assert data["offset"] == 0
    assert data["items"][0]["title"] == "Test Notification 3"


def test_notifications_pagination(test_environment):
    client = test_environment["client"]
    session_factory = test_environment["session_factory"]
    user = test_environment["users"]["admin"]

    create_test_notifications(session_factory, user, count=5)
    login_as(client, user)

    response = client.get(
        "/api/notifications",
        params={"limit": 2, "offset": 1},
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data["items"]) == 2
    assert data["limit"] == 2
    assert data["offset"] == 1
    assert data["items"][0]["title"] == "Test Notification 4"


def test_unread_only_filter_returns_only_unread_notifications(
    test_environment,
):
    client = test_environment["client"]
    session_factory = test_environment["session_factory"]
    user = test_environment["users"]["admin"]

    notification_ids = create_test_notifications(session_factory, user)
    login_as(client, user)

    with session_factory() as db:
        notification = db.get(Notification, notification_ids[0])
        notification.is_read = True
        notification.read_at = datetime.now(UTC)
        db.commit()

    response = client.get(
        "/api/notifications",
        params={"unread_only": True},
    )

    assert response.status_code == 200

    items = response.json()["items"]

    assert len(items) == 2
    assert all(item["is_read"] is False for item in items)


def test_user_can_get_unread_notification_count(test_environment):
    client = test_environment["client"]
    session_factory = test_environment["session_factory"]
    user = test_environment["users"]["admin"]

    notification_ids = create_test_notifications(session_factory, user)
    login_as(client, user)

    with session_factory() as db:
        notification = db.get(Notification, notification_ids[0])
        notification.is_read = True
        notification.read_at = datetime.now(UTC)
        db.commit()

    response = client.get("/api/notifications/unread-count")

    assert response.status_code == 200
    assert response.json()["unread_count"] == 2


def test_user_can_mark_notification_as_read(test_environment):
    client = test_environment["client"]
    session_factory = test_environment["session_factory"]
    user = test_environment["users"]["admin"]

    notification_ids = create_test_notifications(session_factory, user)
    token = login_as(client, user)

    response = client.patch(
        f"/api/notifications/{notification_ids[0]}/read",
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Notification marked as read."
    assert response.json()["notification"]["is_read"] is True
    assert response.json()["notification"]["read_at"] is not None


def test_user_cannot_mark_another_users_notification_as_read(
    test_environment,
):
    client = test_environment["client"]
    session_factory = test_environment["session_factory"]
    users = test_environment["users"]

    notification_ids = create_test_notifications(
        session_factory,
        users["admin"],
        count=1,
    )

    token = login_as(client, users["operator"])

    response = client.patch(
        f"/api/notifications/{notification_ids[0]}/read",
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 404

    with session_factory() as db:
        notification = db.get(Notification, notification_ids[0])

        assert notification.is_read is False


def test_user_can_mark_all_notifications_as_read(test_environment):
    client = test_environment["client"]
    session_factory = test_environment["session_factory"]
    user = test_environment["users"]["admin"]

    create_test_notifications(session_factory, user)
    token = login_as(client, user)

    response = client.post(
        "/api/notifications/read-all",
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 200
    assert response.json()["message"] == "All notifications marked as read."
    assert response.json()["updated_count"] == 3

    unread_response = client.get("/api/notifications/unread-count")

    assert unread_response.status_code == 200
    assert unread_response.json()["unread_count"] == 0


def test_mark_notification_as_read_requires_csrf(test_environment):
    client = test_environment["client"]
    session_factory = test_environment["session_factory"]
    user = test_environment["users"]["admin"]

    notification_ids = create_test_notifications(
        session_factory,
        user,
        count=1,
    )

    login_as(client, user)

    response = client.patch(
        f"/api/notifications/{notification_ids[0]}/read",
    )

    assert response.status_code == 403


def test_mark_all_notifications_as_read_requires_csrf(test_environment):
    client = test_environment["client"]
    user = test_environment["users"]["admin"]

    login_as(client, user)

    response = client.post("/api/notifications/read-all")

    assert response.status_code == 403


def test_invalid_notification_id_returns_not_found(test_environment):
    client = test_environment["client"]
    user = test_environment["users"]["admin"]
    token = login_as(client, user)

    response = client.patch(
        "/api/notifications/invalid-id/read",
        headers={"X-CSRF-Token": token},
    )

    assert response.status_code == 404
