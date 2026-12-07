import logging
import threading

from sqlalchemy.orm import sessionmaker

from app.services.retention_service import cleanup_expired_recordings

logger = logging.getLogger(__name__)


class RetentionWorker:
    def __init__(
        self,
        session_factory: sessionmaker | None = None,
        interval_seconds: int = 3600,
    ):
        self._session_factory = session_factory
        self._interval_seconds = interval_seconds
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def configure(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def run_once(self) -> dict:
        if self._session_factory is None:
            raise RuntimeError("Retention worker has not been configured.")

        with self._session_factory() as db:
            return cleanup_expired_recordings(db)

    def start(self) -> None:
        if self._session_factory is None:
            raise RuntimeError("Retention worker has not been configured.")

        with self._lock:
            if self._thread and self._thread.is_alive():
                return

            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                daemon=True,
                name="eyesecure-retention-worker",
            )
            self._thread.start()

    def stop(self, timeout_seconds: int = 5) -> None:
        self._stop_event.set()
        thread = self._thread

        if thread and thread is not threading.current_thread():
            thread.join(timeout=timeout_seconds)

        self._thread = None

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.run_once()
            except Exception:
                logger.exception("Automatic recording retention cleanup failed.")

            if self._stop_event.wait(self._interval_seconds):
                break


retention_worker = RetentionWorker()
