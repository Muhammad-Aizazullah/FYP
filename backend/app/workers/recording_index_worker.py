import logging
import threading

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.models.recording import Recording
from app.services.frame_index_service import index_recording

logger = logging.getLogger(__name__)


class RecordingIndexWorker:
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
        if not get_settings().ai_indexing_enabled:
            return False
        if self._session_factory is None:
            raise RuntimeError("Recording index worker has not been configured.")

        with self._session_factory() as db:
            recording = db.scalar(
                select(Recording)
                .where(
                    Recording.status == "completed",
                    Recording.index_status.in_(["pending", "failed", "processing"]),
                    Recording.index_attempts < 3,
                )
                .order_by(Recording.started_at.asc())
                .limit(1)
                .with_for_update(skip_locked=True)
            )

            if recording is None:
                return False

            recording_id = recording.id
            recording.index_status = "processing"
            recording.index_attempts += 1
            recording.index_error = None
            db.commit()

        try:
            indexed_frames = index_recording(self._session_factory, recording_id)
            logger.info(
                "Indexed %s frames for recording %s",
                indexed_frames,
                recording_id,
            )
        except Exception as exc:
            logger.exception("Semantic indexing failed for recording %s", recording_id)
            with self._session_factory() as db:
                recording = db.get(Recording, recording_id)
                if recording is not None:
                    recording.index_status = "failed"
                    recording.index_error = str(exc)[:500]
                    db.commit()

        return True

    def start(self) -> None:
        if not get_settings().ai_indexing_enabled:
            return
        if self._session_factory is None:
            raise RuntimeError("Recording index worker has not been configured.")

        with self._lock:
            if self._thread and self._thread.is_alive():
                return

            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                daemon=True,
                name="eyesecure-recording-index",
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
                logger.exception("Recording semantic index worker failed.")

                worked = False

            if not worked and self._stop_event.wait(self._interval_seconds):
                break


recording_index_worker = RecordingIndexWorker()
