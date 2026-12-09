def login(client, email):
    csrf_response = client.get("/api/auth/csrf")
    token = csrf_response.json()["csrf_token"]
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": token},
        json={"email": email, "password": "TestPassword123!"},
    )
    assert response.status_code == 200
    return token


def record_action(client, email):
    client.cookies.clear()
    token = login(client, email)
    response = client.post(
        "/api/notifications/read-all",
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 200


def test_main_admin_can_view_all_manager_and_operator_activity(test_environment):
    client = test_environment["client"]
    record_action(client, "mainadmin@example.com")
    record_action(client, "admin@example.com")
    record_action(client, "operator@example.com")

    client.cookies.clear()
    login(client, "mainadmin@example.com")
    response = client.get("/api/audit-logs", params={"action": "notifications.READ_ALL"})

    assert response.status_code == 200
    assert response.json()["total"] == 3
    assert {item["actor_role"] for item in response.json()["items"]} == {
        "main_admin",
        "admin",
        "security_operator",
    }


def test_admin_can_only_view_operator_activity(test_environment):
    client = test_environment["client"]
    record_action(client, "mainadmin@example.com")
    record_action(client, "admin@example.com")
    record_action(client, "operator@example.com")

    client.cookies.clear()
    login(client, "admin@example.com")
    response = client.get("/api/audit-logs")

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert all(
        item["actor_role"] == "security_operator"
        for item in response.json()["items"]
    )


def test_operator_cannot_view_activity_logs(test_environment):
    client = test_environment["client"]
    login(client, "operator@example.com")

    response = client.get("/api/audit-logs")

    assert response.status_code == 403


def test_audit_search_and_pagination(test_environment):
    client = test_environment["client"]
    record_action(client, "operator@example.com")

    client.cookies.clear()
    login(client, "mainadmin@example.com")
    response = client.get("/api/audit-logs", params={"q": "notifications", "limit": 1})

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["limit"] == 1
    assert response.json()["items"][0]["action"] == "notifications.READ_ALL"


def test_friendly_camera_search_matches_camera_creation(test_environment):
    from app.models.audit import AuditLog

    with test_environment["session_factory"]() as db:
        user = test_environment["users"]["admin"]
        db.add(
            AuditLog(
                actor_id=user.id,
                actor_name=user.full_name,
                actor_email=user.email,
                actor_role=user.role,
                action="cameras.CREATE",
                resource_type="cameras",
                method="POST",
                path="/api/cameras",
                status_code=201,
                ip_address="127.0.0.1",
                user_agent="test",
            )
        )
        db.commit()

    client = test_environment["client"]
    login(client, "mainadmin@example.com")
    response = client.get("/api/audit-logs", params={"q": "camera added"})

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["action"] == "cameras.CREATE"


def test_successful_login_is_recorded(test_environment):
    client = test_environment["client"]
    login(client, "mainadmin@example.com")

    response = client.get("/api/audit-logs")

    assert response.status_code == 200
    assert any(item["action"] == "auth.LOGIN" for item in response.json()["items"])
