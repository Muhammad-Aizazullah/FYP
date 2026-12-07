from datetime import UTC, datetime
from types import SimpleNamespace
import uuid

from app.models.camera import Camera
from app.models.recording import Recording


def login_as(client, user):
    csrf = client.get("/api/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/api/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": user.email, "password": "TestPassword123!"},
    )
    assert response.status_code == 200
    return csrf


def create_recording(test_environment):
    user = test_environment["users"]["admin"]
    with test_environment["session_factory"]() as db:
        camera = Camera(
            name="Search API Camera",
            stream_type="rtsp",
            stream_url=f"rtsp://127.0.0.1/{uuid.uuid4()}",
            created_by=user.id,
        )
        db.add(camera)
        db.flush()
        recording = Recording(
            camera_id=camera.id,
            camera_name_snapshot=camera.name,
            file_name=f"{uuid.uuid4()}.mp4",
            file_path=f"/tmp/{uuid.uuid4()}.mp4",
            status="completed",
            started_at=datetime.now(UTC),
            duration_seconds=60,
            file_size_bytes=1024,
            index_status="failed",
            index_attempts=3,
        )
        db.add(recording)
        db.commit()
        return recording.id


def test_semantic_search_status_requires_authentication(test_environment):
    response = test_environment["client"].get("/api/search/status")

    assert response.status_code == 401


def test_text_search_requires_csrf(test_environment, monkeypatch):
    client = test_environment["client"]
    login_as(client, test_environment["users"]["admin"])
    monkeypatch.setattr(
        "app.api.v1.search.get_settings",
        lambda: SimpleNamespace(ai_indexing_enabled=True),
    )

    response = client.post(
        "/api/search/text",
        json={"query": "person near inventory", "limit": 10},
    )

    assert response.status_code == 403


def test_text_search_uses_local_embedding_service(test_environment, monkeypatch):
    client = test_environment["client"]
    csrf = login_as(client, test_environment["users"]["admin"])
    monkeypatch.setattr(
        "app.api.v1.search.get_settings",
        lambda: SimpleNamespace(ai_indexing_enabled=True),
    )
    monkeypatch.setattr(
        "app.api.v1.search.clip_embedding_service.embed_text",
        lambda _query: [1.0, 0.0],
    )
    monkeypatch.setattr(
        "app.api.v1.search.search_video_frames",
        lambda *_args, **_kwargs: [],
    )

    response = client.post(
        "/api/search/text",
        headers={"X-CSRF-Token": csrf},
        json={"query": "person near inventory", "limit": 10},
    )

    assert response.status_code == 200
    assert response.json()["query_type"] == "text"
    assert response.json()["results"] == []


def test_image_search_rejects_unsupported_content_type(test_environment, monkeypatch):
    client = test_environment["client"]
    csrf = login_as(client, test_environment["users"]["admin"])
    monkeypatch.setattr(
        "app.api.v1.search.get_settings",
        lambda: SimpleNamespace(ai_indexing_enabled=True, ai_max_upload_mb=10),
    )

    response = client.post(
        "/api/search/image",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("payload.txt", b"not an image", "text/plain")},
    )

    assert response.status_code == 415


def test_image_search_enforces_upload_size_limit(test_environment, monkeypatch):
    client = test_environment["client"]
    csrf = login_as(client, test_environment["users"]["admin"])
    monkeypatch.setattr(
        "app.api.v1.search.get_settings",
        lambda: SimpleNamespace(ai_indexing_enabled=True, ai_max_upload_mb=1),
    )

    response = client.post(
        "/api/search/image",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("large.jpg", b"x" * (1024 * 1024 + 1), "image/jpeg")},
    )

    assert response.status_code == 413


def test_only_managers_can_request_recording_reindex(test_environment, monkeypatch):
    recording_id = create_recording(test_environment)
    client = test_environment["client"]
    csrf = login_as(client, test_environment["users"]["operator"])
    monkeypatch.setattr(
        "app.api.v1.search.get_settings",
        lambda: SimpleNamespace(ai_indexing_enabled=True),
    )

    response = client.post(
        f"/api/search/reindex/{recording_id}",
        headers={"X-CSRF-Token": csrf},
    )

    assert response.status_code == 403
