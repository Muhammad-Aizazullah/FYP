import logging
import threading
import uuid

from sqlalchemy.orm import sessionmaker

from app.models.camera import Camera
from app.services.incident_service import (
    create_storage_incident,
    get_active_incidents,
    resolve_storage_incident,
)
from app.services.storage_service import get_storage_status
from app.workers.recording_manager import recording_manager

logger = logging.getLogger(__name__)

MINIMUM_AVAILABLE_BYTES = 64 * 1024 * 1024


class StorageMonitor:
    def __init__(self, interval_seconds: int = 30):
        self._interval_seconds = interval_seconds
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._session_factory: sessionmaker | None = None

    def configure(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def _create_incident(self, camera_id: uuid.UUID) -> bool:
        if self._session_factory is None:
            raise RuntimeError("Storage monitor database session is not configured.")

        with self._session_factory() as db:
            camera = db.get(Camera, camera_id)
            camera_name = camera.name if camera else "Unknown camera"

            _, created = create_storage_incident(
                db=db,
                camera_id=camera_id,
                camera_name=camera_name,
            )

            db.commit()
            return created

    def _resolve_incidents(self) -> int:
        if self._session_factory is None:
            raise RuntimeError("Storage monitor database session is not configured.")

        resolved_count = 0

        with self._session_factory() as db:
            incidents = get_active_incidents(db)

            for incident in incidents:
                if (
                    incident.active_key
                    and incident.active_key.startswith("storage:")
                    and incident.camera_id is not None
                ):
                    resolved = resolve_storage_incident(
                        db,
                        incident.camera_id,
                    )

                    if resolved is not None:
                        resolved_count += 1

            db.commit()

        return resolved_count

    def check_once(self) -> dict:
        storage = get_storage_status()
        available_bytes = storage["available_bytes"]

        stopped_count = 0
        incidents_created = 0
        incidents_resolved = 0

        if available_bytes < MINIMUM_AVAILABLE_BYTES:
            active_recordings = recording_manager.active_recordings()

            for item in active_recordings:
                try:
                    camera_id = uuid.UUID(str(item["camera_id"]))

                    if recording_manager.stop(camera_id):
                        stopped_count += 1

                        try:
                            if self._create_incident(camera_id):
                                incidents_created += 1
                        except Exception:
                            logger.exception(
                                "Could not create a storage incident for camera %s.",
                                camera_id,
                            )

                except (ValueError, TypeError, OSError):
                    logger.exception("Could not stop a recording after storage reached its limit.")

        else:
            try:
                incidents_resolved = self._resolve_incidents()
            except Exception:
                logger.exception("Could not resolve recovered storage incidents.")

        return {
            "available_bytes": available_bytes,
            "stopped_recordings": stopped_count,
            "incidents_created": incidents_created,
            "incidents_resolved": incidents_resolved,
            "storage_safe": available_bytes >= MINIMUM_AVAILABLE_BYTES,
        }

    def start(self) -> None:
        with self._lock:
            if self._thread and self._thread.is_alive():
                return

            self._stop_event.clear()

            self._thread = threading.Thread(
                target=self._run,
                daemon=True,
                name="eyesecure-storage-monitor",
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
                self.check_once()
            except Exception:
                logger.exception("Automatic storage monitoring failed.")

            if self._stop_event.wait(self._interval_seconds):
                break


storage_monitor = StorageMonitor()
