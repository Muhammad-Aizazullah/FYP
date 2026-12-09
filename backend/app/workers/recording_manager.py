import logging
import re
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from subprocess import DEVNULL, PIPE, Popen

from sqlalchemy.orm import sessionmaker

from app.models.camera import Camera
from app.models.recording import Recording
from app.services.storage_service import can_start_recording, get_storage_path
from app.services.stream_service import build_recording_command, validate_recording_file

logger = logging.getLogger(__name__)


class RecordingManager:
    def __init__(
        self,
        session_factory: sessionmaker | None = None,
        popen_factory: Callable = Popen,
        max_concurrent_recordings: int = 4,
    ):
        if max_concurrent_recordings < 1:
            raise ValueError("The recording process limit must be at least one.")
        self._session_factory = session_factory
        self._popen_factory = popen_factory
        self._max_concurrent_recordings = max_concurrent_recordings
        self._processes: dict[uuid.UUID, tuple[Popen, uuid.UUID, float]] = {}
        self._monitor_threads: dict[uuid.UUID, threading.Thread] = {}
        self._deleting_cameras: set[uuid.UUID] = set()
        self._lock = threading.RLock()

    def configure(self, session_factory: sessionmaker) -> None:
        self._session_factory = session_factory

    def active_recordings(self) -> list[dict]:
        with self._lock:
            return [
                {
                    "camera_id": str(camera_id),
                    "recording_id": str(recording_id),
                }
                for camera_id, (process, recording_id, _) in self._processes.items()
                if process.poll() is None
            ]

    def is_recording(self, camera_id: uuid.UUID) -> bool:
        with self._lock:
            entry = self._processes.get(camera_id)
            return bool(entry and entry[0].poll() is None)

    def begin_camera_deletion(self, camera_id: uuid.UUID) -> bool:
        with self._lock:
            if camera_id in self._deleting_cameras:
                return False
            self._deleting_cameras.add(camera_id)
            has_process_entry = camera_id in self._processes

        if has_process_entry:
            try:
                stopped = self.stop(camera_id)
            except Exception:
                stopped = False

            if not stopped:
                self.end_camera_deletion(camera_id)
                return False

        return True

    def end_camera_deletion(self, camera_id: uuid.UUID) -> None:
        with self._lock:
            self._deleting_cameras.discard(camera_id)

    def start(self, camera: Camera) -> Recording:
        if self._session_factory is None:
            raise RuntimeError("Recording manager has not been initialized.")

        with self._lock:
            if camera.id in self._deleting_cameras:
                raise ValueError("This camera is being deleted.")

            existing = self._processes.get(camera.id)
            if existing and existing[0].poll() is None:
                raise ValueError("This camera is already recording.")
            self._processes.pop(camera.id, None)

            active_count = sum(
                process.poll() is None
                for process, _, _ in self._processes.values()
            )
            if active_count >= self._max_concurrent_recordings:
                raise ValueError(
                    f"The maximum of {self._max_concurrent_recordings} concurrent "
                    "recordings has been reached."
                )

            if not camera.is_active:
                raise ValueError("This camera is inactive.")
            if not can_start_recording():
                raise ValueError("Storage capacity is insufficient to start recording.")

            now = datetime.now(UTC)
            folder = get_storage_path() / str(camera.id) / now.strftime("%Y-%m-%d")
            folder.mkdir(parents=True, exist_ok=True)
            filename = f"{now.strftime('%H%M%S')}_{uuid.uuid4().hex[:8]}.mp4"
            output_path = (folder / filename).resolve()

            recording = Recording(
                camera_id=camera.id,
                camera_name_snapshot=camera.name,
                camera_location_snapshot=camera.location,
                camera_description_snapshot=camera.description,
                file_name=filename,
                file_path=str(output_path),
                status="recording",
                started_at=now,
                duration_seconds=0,
                file_size_bytes=0,
            )

            with self._session_factory() as db:
                db.add(recording)
                db.commit()
                db.refresh(recording)
                recording_id = recording.id

            try:
                command = build_recording_command(camera.stream_url, output_path)
                process = self._popen_factory(
                    command,
                    stdin=PIPE,
                    stdout=DEVNULL,
                    stderr=PIPE,
                    shell=False,
                )
                stderr_stream = getattr(process, "stderr", None)
                if stderr_stream is not None:
                    threading.Thread(
                        target=self._log_process_stderr,
                        args=(camera.id, stderr_stream),
                        daemon=True,
                        name=f"eyesecure-recording-stderr-{camera.id}",
                    ).start()
            except Exception:
                try:
                    output_path.unlink(missing_ok=True)
                except OSError:
                    pass
                with self._session_factory() as db:
                    failed = db.get(Recording, recording_id)
                    if failed is not None:
                        failed.status = "failed"
                        failed.ended_at = datetime.now(UTC)
                        failed.duration_seconds = 0
                        failed.file_size_bytes = 0
                        db.commit()
                raise

            started = time.monotonic()
            self._processes[camera.id] = (process, recording_id, started)
            monitor = threading.Thread(
                target=self._monitor,
                args=(camera.id, process, recording_id, started, output_path),
                daemon=True,
                name=f"eyesecure-recording-{camera.id}",
            )
            self._monitor_threads[camera.id] = monitor
            monitor.start()

            with self._session_factory() as db:
                return db.get(Recording, recording_id)


    @staticmethod
    def _log_process_stderr(camera_id: uuid.UUID, stream) -> None:
        for raw_line in stream:
            line = (
                raw_line.decode("utf-8", errors="replace")
                if isinstance(raw_line, bytes)
                else str(raw_line)
            )
            line = re.sub(
                r"(?i)\b(https?|rtsps?)://([^/@\s]+)@",
                r"\1://[credentials-redacted]@",
                line,
            )
            line = re.sub(
                r"(?i)([?&](?:password|passwd|pass|pwd|token|key|auth|secret)=)[^&\s]+",
                r"\1[redacted]",
                line,
            )
            if line.strip():
                logger.warning("FFmpeg recording %s: %s", camera_id, line.strip())

    def stop(self, camera_id: uuid.UUID, timeout_seconds: int = 15) -> bool:
        with self._lock:
            entry = self._processes.get(camera_id)
            if entry is None:
                return False
            process = entry[0]

        if process.poll() is None:
            try:
                if process.stdin is not None:
                    process.stdin.write(b"q\n")
                    process.stdin.flush()
                else:
                    process.terminate()
            except (BrokenPipeError, OSError):
                process.terminate()

            try:
                process.wait(timeout=timeout_seconds)
            except Exception:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except Exception:
                    process.kill()
                    try:
                        process.wait(timeout=5)
                    except Exception:
                        return False

        thread = self._monitor_threads.get(camera_id)
        if thread and thread is not threading.current_thread():
            thread.join(timeout=timeout_seconds + 2)
            if thread.is_alive():
                return False
        return process.poll() is not None

    def stop_all(self, timeout_seconds: int = 10) -> None:
        with self._lock:
            camera_ids = list(self._processes)
        for camera_id in camera_ids:
            self.stop(camera_id, timeout_seconds)

    def _monitor(
        self,
        camera_id: uuid.UUID,
        process: Popen,
        recording_id: uuid.UUID,
        started: float,
        output_path: Path,
    ) -> None:
        return_code = process.wait()
        ended = datetime.now(UTC)
        duration = max(0, int(time.monotonic() - started))
        try:
            file_size = output_path.stat().st_size if output_path.is_file() else 0
        except OSError:
            file_size = 0

        try:
            with self._session_factory() as db:
                recording = db.get(Recording, recording_id)
                if recording is not None:
                    is_valid = (
                        return_code == 0
                        and file_size > 0
                        and validate_recording_file(output_path)
                    )
                    recording.status = "completed" if is_valid else "failed"
                    recording.ended_at = ended
                    recording.duration_seconds = duration
                    recording.file_size_bytes = file_size
                    db.commit()
        finally:
            with self._lock:
                current = self._processes.get(camera_id)
                if current and current[1] == recording_id:
                    self._processes.pop(camera_id, None)
                    self._monitor_threads.pop(camera_id, None)


recording_manager = RecordingManager()
