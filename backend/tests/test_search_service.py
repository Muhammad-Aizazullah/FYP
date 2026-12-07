import uuid
from datetime import UTC, datetime, timedelta

import numpy as np
from sqlalchemy import select

from app.models.camera import Camera
from app.models.camera_permission import CameraPermission
from app.models.recording import Recording
from app.models.video_frame_embedding import VideoFrameEmbedding
from app.services.search_service import get_search_index_status, search_video_frames


def create_indexed_recording(db, user, camera_name, vector, camera=None):
    recording = Recording(
        camera_id=camera.id if camera else None,
        camera_name_snapshot=camera_name,
        file_name=f"{uuid.uuid4()}.mp4",
        file_path=f"/tmp/{uuid.uuid4()}.mp4",
        status="completed",
        started_at=datetime.now(UTC) - timedelta(minutes=5),
        ended_at=datetime.now(UTC),
        duration_seconds=120,
        file_size_bytes=1024,
        index_status="completed",
        index_attempts=1,
        indexed_at=datetime.now(UTC),
    )
    db.add(recording)
    db.flush()

    frame = VideoFrameEmbedding(
        recording_id=recording.id,
        camera_id=camera.id if camera else None,
        camera_name_snapshot=camera_name,
        frame_timestamp_seconds=30,
        frame_relative_path=f"search-index/{recording.id}/frame_000001.jpg",
        embedding=np.asarray(vector, dtype=np.float32).tobytes(),
        embedding_dimension=len(vector),
    )
    db.add(frame)
    db.flush()
    return recording, frame


def create_camera(db, user, name):
    camera = Camera(
        name=name,
        stream_type="rtsp",
        stream_url=f"rtsp://127.0.0.1/{uuid.uuid4()}",
        created_by=user.id,
    )
    db.add(camera)
    db.flush()
    return camera


def test_semantic_search_ranks_closest_vectors(test_environment):
    with test_environment["session_factory"]() as db:
        user = test_environment["users"]["admin"]
        first_camera = create_camera(db, user, "North Entrance")
        second_camera = create_camera(db, user, "Inventory Room")
        _, first_frame = create_indexed_recording(
            db, user, "North Entrance", [1.0, 0.0], first_camera
        )
        _, second_frame = create_indexed_recording(
            db, user, "Inventory Room", [0.0, 1.0], second_camera
        )
        db.commit()

        results = search_video_frames(
            db,
            user,
            np.asarray([0.9, 0.1], dtype=np.float32),
            limit=2,
        )

        assert len(results) == 2
        assert results[0]["frame_id"] == str(first_frame.id)
        assert results[1]["frame_id"] == str(second_frame.id)
        assert results[0]["similarity"] > results[1]["similarity"]


def test_operator_search_is_limited_to_assigned_cameras(test_environment):
    with test_environment["session_factory"]() as db:
        admin = test_environment["users"]["admin"]
        operator = test_environment["users"]["operator"]
        allowed_camera = create_camera(db, admin, "Allowed Camera")
        restricted_camera = create_camera(db, admin, "Restricted Camera")
        db.add(
            CameraPermission(
                camera_id=allowed_camera.id,
                user_id=operator.id,
            )
        )
        _, allowed_frame = create_indexed_recording(
            db, admin, "Allowed Camera", [1.0, 0.0], allowed_camera
        )
        create_indexed_recording(
            db, admin, "Restricted Camera", [0.99, 0.01], restricted_camera
        )
        db.commit()

        results = search_video_frames(
            db,
            operator,
            np.asarray([1.0, 0.0], dtype=np.float32),
        )

        assert len(results) == 1
        assert results[0]["frame_id"] == str(allowed_frame.id)


def test_search_status_is_scoped_to_operator_permissions(test_environment):
    with test_environment["session_factory"]() as db:
        admin = test_environment["users"]["admin"]
        operator = test_environment["users"]["operator"]
        allowed_camera = create_camera(db, admin, "Assigned Camera")
        restricted_camera = create_camera(db, admin, "Unassigned Camera")
        db.add(
            CameraPermission(
                camera_id=allowed_camera.id,
                user_id=operator.id,
            )
        )
        create_indexed_recording(db, admin, "Assigned Camera", [1.0, 0.0], allowed_camera)
        create_indexed_recording(db, admin, "Unassigned Camera", [0.0, 1.0], restricted_camera)
        db.commit()

        status = get_search_index_status(db, operator)

        assert status["completed_recordings"] == 1
        assert status["indexed_recordings"] == 1
        assert status["indexed_frames"] == 1


def test_search_ignores_incomplete_index_rows(test_environment):
    with test_environment["session_factory"]() as db:
        user = test_environment["users"]["admin"]
        camera = create_camera(db, user, "Indexing Camera")
        recording, frame = create_indexed_recording(
            db, user, "Indexing Camera", [1.0, 0.0], camera
        )
        recording.index_status = "processing"
        db.commit()

        results = search_video_frames(
            db,
            user,
            np.asarray([1.0, 0.0], dtype=np.float32),
        )

        assert results == []
