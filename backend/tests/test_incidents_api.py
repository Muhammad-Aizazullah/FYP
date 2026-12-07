from sqlalchemy import select

from app.models.camera import Camera
from app.models.camera_permission import CameraPermission
from app.models.incident import Incident
from app.services.incident_service import create_storage_incident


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


def create_camera(db, user, name):
    camera = Camera(
        name=name,
        location="Inventory Room",
        description="Incident API test camera",
        stream_type="rtsp",
        stream_url="rtsp://localhost:8554/test",
        created_by=user.id,
        is_active=True,
    )

    db.add(camera)
    db.commit()
    db.refresh(camera)

    return camera


def assign_operator(db, camera, operator):
    permission = CameraPermission(
        camera_id=camera.id,
        user_id=operator.id,
    )

    db.add(permission)
    db.commit()


def create_incident(db, camera):
    create_storage_incident(
        db=db,
        camera_id=camera.id,
        camera_name=camera.name,
    )

    db.commit()


def prepare_incidents(test_environment):
    session_factory = test_environment["session_factory"]
    users = test_environment["users"]

    with session_factory() as db:
        camera_one = create_camera(
            db,
            users["main_admin"],
            "Inventory Camera",
        )
        camera_two = create_camera(
            db,
            users["main_admin"],
            "Entrance Camera",
        )

        assign_operator(db, camera_one, users["operator"])

        create_incident(db, camera_one)
        create_incident(db, camera_two)

        return camera_one.id, camera_two.id


def test_unauthenticated_user_cannot_view_incidents(test_environment):
    client = test_environment["client"]

    response = client.get("/api/incidents/active")

    assert response.status_code == 401


def test_main_admin_can_view_all_active_incidents(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    prepare_incidents(test_environment)
    login_as(client, users["main_admin"])

    response = client.get("/api/incidents/active")

    assert response.status_code == 200
    assert len(response.json()["items"]) == 2


def test_admin_can_view_all_active_incidents(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    prepare_incidents(test_environment)
    login_as(client, users["admin"])

    response = client.get("/api/incidents/active")

    assert response.status_code == 200
    assert len(response.json()["items"]) == 2


def test_operator_only_sees_assigned_camera_incidents(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    camera_one_id, _ = prepare_incidents(test_environment)
    login_as(client, users["operator"])

    response = client.get("/api/incidents/active")

    assert response.status_code == 200

    items = response.json()["items"]

    assert len(items) == 1
    assert items[0]["camera_id"] == str(camera_one_id)


def test_operator_can_filter_incidents_for_assigned_camera(
    test_environment,
):
    client = test_environment["client"]
    users = test_environment["users"]

    camera_one_id, _ = prepare_incidents(test_environment)
    login_as(client, users["operator"])

    response = client.get(
        "/api/incidents/active",
        params={"camera_id": str(camera_one_id)},
    )

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert response.json()["items"][0]["camera_id"] == str(camera_one_id)


def test_operator_cannot_access_unassigned_camera_incidents(
    test_environment,
):
    client = test_environment["client"]
    users = test_environment["users"]

    _, camera_two_id = prepare_incidents(test_environment)
    login_as(client, users["operator"])

    response = client.get(
        "/api/incidents/active",
        params={"camera_id": str(camera_two_id)},
    )

    assert response.status_code == 403


def test_invalid_camera_id_is_rejected(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    login_as(client, users["admin"])

    response = client.get(
        "/api/incidents/active",
        params={"camera_id": "invalid-camera-id"},
    )

    assert response.status_code == 422


def test_resolved_incidents_are_not_returned(test_environment):
    client = test_environment["client"]
    users = test_environment["users"]

    prepare_incidents(test_environment)

    with test_environment["session_factory"]() as db:
        incident = db.scalar(select(Incident).where(Incident.status == "active"))

        assert incident is not None

        incident.status = "resolved"
        incident.active_key = None
        db.commit()

    login_as(client, users["main_admin"])

    response = client.get("/api/incidents/active")

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    assert all(item["status"] == "active" for item in response.json()["items"])
