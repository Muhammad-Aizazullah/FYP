import logging
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.models.camera import Camera
from app.services.stream_service import inspect_stream
from app.workers.live_stream_manager import live_stream_manager
from app.workers.recording_manager import recording_manager

logger = logging.getLogger(__name__)


class CameraMonitor:
    def __init__(
        self,
        session_factory: sessionmaker | None = None,
        probe: Callable = inspect_stream,
        interval_seconds: int = 20,
        failure_threshold: int = 2,
    ):
        self._session_factory = session_factory
        self._probe = probe
        self._interval_seconds = interval_seconds
        self._failure_threshold = failure_threshold
        self._states: dict[uuid.UUID, dict] = {}
        self._suppressed_auto_start: dict[str, set[uuid.UUID]] = {
            "recording": set(),
            "live": set(),
        }
        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._wake_event = threading.Event()
        self._thread: threading.Thread | None = None

    def configure(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def start(self) -> None:
        if self._session_factory is None:
            raise RuntimeError("Camera monitor has not been configured.")
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._wake_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                daemon=True,
                name="eyesecure-camera-monitor",
            )
            self._thread.start()

    def stop(self, timeout_seconds: int = 5) -> None:
        self._stop_event.set()
        self._wake_event.set()
        thread = self._thread
        if thread and thread is not threading.current_thread():
            thread.join(timeout=timeout_seconds)
        self._thread = None

    def request_check(self) -> None:
        self._wake_event.set()

    def suppress_auto_start(self, camera_id: uuid.UUID, service: str) -> None:
        if service not in self._suppressed_auto_start:
            raise ValueError("Unknown camera service.")
        with self._lock:
            self._suppressed_auto_start[service].add(camera_id)

    def resume_auto_start(self, camera_id: uuid.UUID, service: str) -> None:
        if service not in self._suppressed_auto_start:
            raise ValueError("Unknown camera service.")
        with self._lock:
            self._suppressed_auto_start[service].discard(camera_id)

    def reset(self) -> None:
        with self._lock:
            self._states.clear()
            for cameras in self._suppressed_auto_start.values():
                cameras.clear()

    def clear_camera(self, camera_id: uuid.UUID) -> None:
        with self._lock:
            self._states.pop(camera_id, None)
            for cameras in self._suppressed_auto_start.values():
                cameras.discard(camera_id)

    def get_status(self, camera_id: uuid.UUID) -> dict:
        with self._lock:
            state = self._states.get(camera_id)
            if state is None:
                return {
                    "camera_id": str(camera_id),
                    "status": "unknown",
                    "available": None,
                    "last_checked_at": None,
                    "last_online_at": None,
                    "consecutive_failures": 0,
                    "stream_count": 0,
                }
            return self._serialize(camera_id, state)

    def get_all_statuses(self, cameras: list[Camera]) -> list[dict]:
        return [self.get_status(camera.id) for camera in cameras]

    def check_once(self) -> None:
        if self._session_factory is None:
            raise RuntimeError("Camera monitor has not been configured.")

        with self._session_factory() as db:
            cameras = list(db.scalars(select(Camera)).all())
            camera_data = [(camera.id, camera.stream_url, camera.is_active) for camera in cameras]
            camera_by_id = {camera.id: camera for camera in cameras}

        current_camera_ids = {item[0] for item in camera_data}
        with self._lock:
            stale_camera_ids = set(self._states) - current_camera_ids
            for camera_id in stale_camera_ids:
                self._states.pop(camera_id, None)
                for suppressed in self._suppressed_auto_start.values():
                    suppressed.discard(camera_id)

        active_cameras = [item for item in camera_data if item[2]]
        with ThreadPoolExecutor(max_workers=4) as executor:
            probe_results = dict(
                zip(
                    (item[0] for item in active_cameras),
                    executor.map(self._probe_camera, active_cameras),
                    strict=True,
                )
            )

        for camera_id, _, is_active in camera_data:
            checked_at = datetime.now(UTC)

            if not is_active:
                with self._lock:
                    self._states[camera_id] = {
                        "status": "inactive",
                        "available": None,
                        "last_checked_at": checked_at,
                        "last_online_at": None,
                        "consecutive_failures": 0,
                        "stream_count": 0,
                    }
                    for suppressed in self._suppressed_auto_start.values():
                        suppressed.discard(camera_id)

                if recording_manager.is_recording(camera_id):
                    recording_manager.stop(camera_id)
                if live_stream_manager.is_live(camera_id):
                    live_stream_manager.stop(camera_id)
                continue

            available, stream_count = probe_results[camera_id]
            should_stop_services = False

            with self._lock:
                previous = self._states.get(camera_id, {})
                failures = 0 if available else previous.get("consecutive_failures", 0) + 1

                if available:
                    state = "online"
                    last_online_at = checked_at
                elif failures >= self._failure_threshold:
                    state = "offline"
                    last_online_at = previous.get("last_online_at")
                    should_stop_services = True
                    for suppressed in self._suppressed_auto_start.values():
                        suppressed.discard(camera_id)
                else:
                    state = "degraded"
                    last_online_at = previous.get("last_online_at")

                self._states[camera_id] = {
                    "status": state,
                    "available": available,
                    "last_checked_at": checked_at,
                    "last_online_at": last_online_at,
                    "consecutive_failures": failures,
                    "stream_count": stream_count,
                }

            if should_stop_services:
                if recording_manager.is_recording(camera_id):
                    recording_manager.stop(camera_id)
                if live_stream_manager.is_live(camera_id):
                    live_stream_manager.stop(camera_id)
                continue

            if available:
                camera = camera_by_id[camera_id]
                with self._lock:
                    recording_suppressed = camera_id in self._suppressed_auto_start["recording"]
                    live_suppressed = camera_id in self._suppressed_auto_start["live"]

                if not recording_suppressed and not recording_manager.is_recording(camera_id):
                    try:
                        recording_manager.start(camera)
                    except (OSError, RuntimeError, ValueError) as exc:
                        logger.warning(
                            "Automatic recording could not start for camera %s: %s",
                            camera_id,
                            exc,
                        )

                if not live_suppressed and not live_stream_manager.is_live(camera_id):
                    try:
                        live_stream_manager.start(camera)
                    except (OSError, RuntimeError, ValueError) as exc:
                        logger.warning(
                            "Automatic live view could not start for camera %s: %s",
                            camera_id,
                            exc,
                        )

    def _probe_camera(self, camera_data: tuple) -> tuple[bool, int]:
        _, stream_url, _ = camera_data
        try:
            result = self._probe(stream_url)
            available = bool(result.get("available"))
            stream_count = len(result.get("streams", [])) if available else 0
            return available, stream_count
        except Exception:
            return False, 0

    def _run(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.check_once()
            except Exception:
                logger.exception("Camera health check failed.")
            self._wake_event.wait(self._interval_seconds)
            self._wake_event.clear()

    @staticmethod
    def _serialize(camera_id: uuid.UUID, state: dict) -> dict:
        return {
            "camera_id": str(camera_id),
            "status": state["status"],
            "available": state["available"],
            "last_checked_at": (
                state["last_checked_at"].isoformat() if state["last_checked_at"] else None
            ),
            "last_online_at": (
                state["last_online_at"].isoformat() if state["last_online_at"] else None
            ),
            "consecutive_failures": state["consecutive_failures"],
            "stream_count": state["stream_count"],
        }


camera_monitor = CameraMonitor()
