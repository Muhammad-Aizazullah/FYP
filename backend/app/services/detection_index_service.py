import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.core.ai_runtime import ai_processing_lock
from app.models.detection_event import DetectionEvent
from app.models.recording import Recording
from app.services.storage_service import validate_storage_file_path
from app.services.yolo_tracking_service import yolo_tracking_service

DETECTION_BATCH_SIZE = 1000


def detect_recording(
    session_factory: sessionmaker,
    recording_id: uuid.UUID,
) -> int:
    with session_factory() as db:
        recording = db.get(Recording, recording_id)
        if recording is None:
            return 0
        if recording.status != "completed":
            raise ValueError("Only completed recordings can be processed for object detection.")

        file_path = validate_storage_file_path(recording.file_path)
        if not file_path.is_file():
            raise ValueError("The recording media file is not available.")

        started_at = recording.started_at
        camera_id = recording.camera_id
        camera_name = recording.camera_name_snapshot

        db.execute(
            delete(DetectionEvent).where(
                DetectionEvent.recording_id == recording_id
            )
        )
        db.commit()

    event_batch = []
    total_events = 0

    try:
        with ai_processing_lock:
            detections = yolo_tracking_service.detect_video(file_path)

            for detection in detections:
                timestamp = float(detection["timestamp_seconds"])
                event_batch.append(
                    DetectionEvent(
                        recording_id=recording_id,
                        camera_id=camera_id,
                        camera_name_snapshot=camera_name,
                        detected_at=started_at + timedelta(seconds=timestamp),
                        timestamp_seconds=timestamp,
                        class_id=int(detection["class_id"]),
                        class_name=str(detection["class_name"])[:100],
                        confidence=float(detection["confidence"]),
                        track_id=detection["track_id"],
                        bounding_box=detection["bounding_box"],
                    )
                )

                if len(event_batch) >= DETECTION_BATCH_SIZE:
                    with session_factory() as db:
                        current_recording = db.get(Recording, recording_id)
                        if current_recording is None:
                            raise RuntimeError("Recording was deleted during object detection.")
                        for event in event_batch:
                            event.camera_id = current_recording.camera_id
                        db.add_all(event_batch)
                        db.commit()
                    total_events += len(event_batch)
                    event_batch = []

        if event_batch:
            with session_factory() as db:
                current_recording = db.get(Recording, recording_id)
                if current_recording is None:
                    raise RuntimeError("Recording was deleted during object detection.")
                for event in event_batch:
                    event.camera_id = current_recording.camera_id
                db.add_all(event_batch)
                db.commit()
            total_events += len(event_batch)

        with session_factory() as db:
            recording = db.get(Recording, recording_id)
            if recording is not None:
                recording.detection_status = "completed"
                recording.detection_error = None
                recording.detected_at = datetime.now(UTC)
                db.commit()

        return total_events
    except Exception:
        with session_factory() as db:
            db.execute(
                delete(DetectionEvent).where(
                    DetectionEvent.recording_id == recording_id
                )
            )
            db.commit()
        raise
