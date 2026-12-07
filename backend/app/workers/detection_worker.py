import logging
import threading

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.models.recording import Recording
from app.services.detection_index_service import detect_recording

logger = logging.getLogger(__name__)


class DetectionWorker:
    def __init__(
        self,
        session_factory: sessionmaker | None = None,
        interval_seconds: int = 30,
    ):
        self._session_factory = session_factory
        self._interval_seconds = interval_seconds
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def configure(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def run_once(self) -> bool:
        if not get_settings().object_detection_enabled:
            return False
        if self._session_factory is None:
            raise RuntimeError("Detection worker has not been configured.")

        with self._session_factory() as db:
            recording = db.scalar(
                select(Recording)
                .where(
                    Recording.status == "completed",
                    Recording.detection_status.in_(["pending", "failed", "processing"]),
                    Recording.detection_attempts < 3,
                )
                .order_by(Recording.started_at.asc())
                .limit(1)
                .with_for_update(skip_locked=True)
            )

            if recording is None:
                return False

            recording_id = recording.id
            recording.detection_status = "processing"
            recording.detection_attempts += 1
            recording.detection_error = None
            db.commit()

        try:
            detection_count = detect_recording(self._session_factory, recording_id)
            logger.info(
                "Indexed %s object detections for recording %s",
                detection_count,
                recording_id,
            )
        except Exception as exc:
            logger.exception("Object detection failed for recording %s", recording_id)
            with self._session_factory() as db:
                recording = db.get(Recording, recording_id)
                if recording is not None:
                    recording.detection_status = "failed"
                    recording.detection_error = str(exc)[:500]
                    db.commit()

        return True

    def start(self) -> None:
        if not get_settings().object_detection_enabled:
            return
        if self._session_factory is None:
            raise RuntimeError("Detection worker has not been configured.")

        with self._lock:
            if self._thread and self._thread.is_alive():
                return

            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                daemon=True,
                name="eyesecure-detection",
            )
            self._thread.start()

    def stop(self, timeout_seconds: int = 120) -> None:
        self._stop_event.set()
        thread = self._thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=timeout_seconds)
        self._thread = None

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                worked = self.run_once()
            except Exception:
                logger.exception("Object detection worker failed.")
                worked = False

            if not worked and self._stop_event.wait(self._interval_seconds):
                break


detection_worker = DetectionWorker()
