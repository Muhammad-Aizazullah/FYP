from datetime import UTC, datetime
from pathlib import Path
from app.models.detection_event import DetectionEvent
from app.models.recording import Recording
from app.services import detection_index_service


def test_detection_index_persists_bytetrack_events(
    test_environment,
    tmp_path,
    monkeypatch,
):
    media_file = tmp_path / "recording.mp4"
    media_file.write_bytes(b"video")
    recording = Recording(
        camera_id=None,
        camera_name_snapshot="Archive Camera",
        file_name="recording.mp4",
        file_path=str(media_file),
        status="completed",
        started_at=datetime.now(UTC),
        duration_seconds=20,
        file_size_bytes=5,
        index_status="completed",
        detection_status="processing",
        detection_attempts=1,
    )
    with test_environment["session_factory"]() as db:
        db.add(recording)
        db.commit()
        recording_id = recording.id

    monkeypatch.setattr(
        detection_index_service,
        "validate_storage_file_path",
        lambda value: Path(value),
    )
    monkeypatch.setattr(
        detection_index_service.yolo_tracking_service,
        "detect_video",
        lambda _path: iter(
            [
                {
                    "timestamp_seconds": 0.0,
                    "class_id": 0,
                    "class_name": "person",
                    "confidence": 0.91,
                    "track_id": 12,
                    "bounding_box": {"x1": 1, "y1": 2, "x2": 30, "y2": 50},
                },
                {
                    "timestamp_seconds": 5.0,
                    "class_id": 24,
                    "class_name": "backpack",
                    "confidence": 0.88,
                    "track_id": 18,
                    "bounding_box": {"x1": 4, "y1": 5, "x2": 40, "y2": 60},
                },
            ]
        ),
    )

    count = detection_index_service.detect_recording(
        test_environment["session_factory"],
        recording_id,
    )

    with test_environment["session_factory"]() as db:
        refreshed = db.get(Recording, recording_id)
        events = (
            db.query(DetectionEvent)
            .filter_by(recording_id=recording_id)
            .order_by(DetectionEvent.timestamp_seconds)
            .all()
        )

        assert count == 2
        assert refreshed.detection_status == "completed"
        assert refreshed.detected_at is not None
        assert [event.class_name for event in events] == ["person", "backpack"]
        assert [event.track_id for event in events] == [12, 18]
        assert events[1].detected_at > events[0].detected_at


def test_detection_index_failure_removes_partial_events(
    test_environment,
    tmp_path,
    monkeypatch,
):
    media_file = tmp_path / "failed-recording.mp4"
    media_file.write_bytes(b"video")
    recording = Recording(
        camera_id=None,
        camera_name_snapshot="Archive Camera",
        file_name="failed-recording.mp4",
        file_path=str(media_file),
        status="completed",
        started_at=datetime.now(UTC),
        duration_seconds=20,
        file_size_bytes=5,
        detection_status="processing",
        detection_attempts=1,
    )
    with test_environment["session_factory"]() as db:
        db.add(recording)
        db.commit()
        recording_id = recording.id

    monkeypatch.setattr(
        detection_index_service,
        "validate_storage_file_path",
        lambda value: Path(value),
    )
    monkeypatch.setattr(detection_index_service, "DETECTION_BATCH_SIZE", 1)

    def fail_after_one():
        yield {
            "timestamp_seconds": 0.0,
            "class_id": 0,
            "class_name": "person",
            "confidence": 0.9,
            "track_id": 1,
            "bounding_box": {"x1": 1, "y1": 2, "x2": 3, "y2": 4},
        }
        raise RuntimeError("tracking failed")

    monkeypatch.setattr(
        detection_index_service.yolo_tracking_service,
        "detect_video",
        lambda _path: fail_after_one(),
    )

    try:
        detection_index_service.detect_recording(
            test_environment["session_factory"],
            recording_id,
        )
    except RuntimeError:
        pass
    else:
        raise AssertionError("Expected detection failure.")

    with test_environment["session_factory"]() as db:
        assert (
            db.query(DetectionEvent)
            .filter_by(recording_id=recording_id)
            .count()
            == 0
        )
