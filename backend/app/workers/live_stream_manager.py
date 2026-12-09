import logging
import re
import shutil
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from subprocess import DEVNULL, PIPE, Popen

from app.models.camera import Camera
from app.services.stream_service import build_live_stream_command

logger = logging.getLogger(__name__)


class LiveStreamManager:
    def __init__(
        self,
        popen_factory: Callable = Popen,
        command_builder: Callable = build_live_stream_command,
        max_concurrent_streams: int = 4,
        output_root: Path | None = None,
    ):
        if max_concurrent_streams < 1:
            raise ValueError("The live stream process limit must be at least one.")
        self._popen_factory = popen_factory
        self._command_builder = command_builder
        self._max_concurrent_streams = max_concurrent_streams
        self._output_root = output_root or Path(tempfile.gettempdir()) / "eyesecure-live"
        self._processes: dict[uuid.UUID, tuple[Popen, datetime, Path, float]] = {}
        self._lock = threading.RLock()

    def is_live(self, camera_id: uuid.UUID) -> bool:
        with self._lock:
            entry = self._processes.get(camera_id)
            if entry is None:
                return False
            if entry[0].poll() is None:
                return True
            self._cleanup_locked(camera_id)
            return False

    def start(self, camera: Camera) -> dict:
        if not camera.is_active:
            raise ValueError("This camera is inactive.")

        with self._lock:
            existing = self._processes.get(camera.id)
            if existing and existing[0].poll() is None:
                raise ValueError("Live monitoring is already active for this camera.")
            if existing:
                self._cleanup_locked(camera.id)

            active_count = sum(
                process.poll() is None
                for process, _, _, _ in self._processes.values()
            )
            if active_count >= self._max_concurrent_streams:
                raise ValueError(
                    f"The maximum of {self._max_concurrent_streams} concurrent live streams "
                    "has been reached."
                )

            output_directory = self._output_root / str(camera.id)
            shutil.rmtree(output_directory, ignore_errors=True)
            output_directory.mkdir(parents=True, exist_ok=True)

            try:
                command = self._command_builder(camera.stream_url, output_directory)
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
                        name=f"eyesecure-live-stderr-{camera.id}",
                    ).start()
            except Exception:
                shutil.rmtree(output_directory, ignore_errors=True)
                raise

            started_at = datetime.now(UTC)
            self._processes[camera.id] = (
                process,
                started_at,
                output_directory,
                time.monotonic(),
            )

            return {
                "camera_id": str(camera.id),
                "status": "starting",
                "started_at": started_at.isoformat(),
            }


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
                logger.warning("FFmpeg live stream %s: %s", camera_id, line.strip())

    def stop(self, camera_id: uuid.UUID, timeout_seconds: int = 5) -> bool:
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
                if process.poll() is None:
                    try:
                        process.terminate()
                    except OSError:
                        pass

            try:
                process.wait(timeout=timeout_seconds)
            except Exception:
                if process.poll() is None:
                    try:
                        process.terminate()
                    except OSError:
                        pass
                try:
                    process.wait(timeout=3)
                except Exception:
                    try:
                        process.kill()
                    except OSError:
                        pass
                    try:
                        process.wait(timeout=3)
                    except Exception:
                        return False

        if process.poll() is None:
            return False

        with self._lock:
            current = self._processes.get(camera_id)
            if current is not None and current[0] is process:
                self._cleanup_locked(camera_id)

        return True

    def stop_all(self, timeout_seconds: int = 5) -> None:
        with self._lock:
            camera_ids = list(self._processes)

        for camera_id in camera_ids:
            self.stop(camera_id, timeout_seconds)

    def get_status(self, camera_id: uuid.UUID) -> dict:
        with self._lock:
            entry = self._processes.get(camera_id)
            if entry is None:
                return {
                    "camera_id": str(camera_id),
                    "is_live": False,
                    "playlist_ready": False,
                    "started_at": None,
                }

            process, started_at, output_directory, _ = entry
            self._processes[camera_id] = (
                process,
                started_at,
                output_directory,
                time.monotonic(),
            )
            if process.poll() is not None:
                self._cleanup_locked(camera_id)
                return {
                    "camera_id": str(camera_id),
                    "is_live": False,
                    "playlist_ready": False,
                    "started_at": None,
                }

            playlist_path = output_directory / "index.m3u8"
            return {
                "camera_id": str(camera_id),
                "is_live": True,
                "playlist_ready": playlist_path.is_file() and playlist_path.stat().st_size > 0,
                "started_at": started_at.isoformat(),
            }

    def get_playlist_path(self, camera_id: uuid.UUID) -> Path | None:
        with self._lock:
            entry = self._processes.get(camera_id)
            if entry is None or entry[0].poll() is not None:
                if entry is not None:
                    self._cleanup_locked(camera_id)
                return None

            self._processes[camera_id] = (
                entry[0], entry[1], entry[2], time.monotonic()
            )
            playlist_path = entry[2] / "index.m3u8"
            return playlist_path if playlist_path.is_file() else None

    def get_segment_path(self, camera_id: uuid.UUID, filename: str) -> Path | None:
        if not re.fullmatch(r"segment_\d{5,}\.ts", filename):
            return None

        with self._lock:
            entry = self._processes.get(camera_id)
            if entry is None or entry[0].poll() is not None:
                if entry is not None:
                    self._cleanup_locked(camera_id)
                return None

            self._processes[camera_id] = (
                entry[0], entry[1], entry[2], time.monotonic()
            )
            segment_path = (entry[2] / filename).resolve()
            try:
                segment_path.relative_to(entry[2].resolve())
            except ValueError:
                return None

            return segment_path if segment_path.is_file() else None

    def stop_idle_streams(self, idle_timeout_seconds: int = 90) -> None:
        cutoff = time.monotonic() - idle_timeout_seconds
        with self._lock:
            idle_camera_ids = [
                camera_id
                for camera_id, (process, _, _, last_access) in self._processes.items()
                if process.poll() is None and last_access < cutoff
            ]

        for camera_id in idle_camera_ids:
            self.stop(camera_id)

    def _cleanup_locked(self, camera_id: uuid.UUID) -> None:
        entry = self._processes.pop(camera_id, None)
        if entry is not None:
            shutil.rmtree(entry[2], ignore_errors=True)


live_stream_manager = LiveStreamManager()
