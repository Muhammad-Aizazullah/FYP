import time
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.camera import Camera
from app.models.recording import Recording
from app.services import stream_service
from app.workers.recording_manager import RecordingManager


def test_build_recording_command_uses_rtsp_tcp(monkeypatch, tmp_path):
    monkeypatch.setattr(stream_service, "get_ffmpeg_binary", lambda: "ffmpeg-test")
    output = tmp_path / "camera.mp4"

    command = stream_service.build_recording_command(
        "rtsp://camera.local/stream",
        output,
    )

    assert command[0] == "ffmpeg-test"
    assert command[command.index("-rtsp_transport") + 1] == "tcp"
    assert command[command.index("-c:v") + 1] == "libx264"
    assert command[command.index("-pix_fmt") + 1] == "yuv420p"
    assert command[command.index("-c:a") + 1] == "aac"
    assert command[command.index("-movflags") + 1] == "+faststart"
    assert command[-1] == str(output)
    assert "shell" not in command


def test_build_recording_command_supports_http(monkeypatch, tmp_path):
    monkeypatch.setattr(stream_service, "get_ffmpeg_binary", lambda: "ffmpeg-test")

    command = stream_service.build_recording_command(
        "http://camera.local/video",
        tmp_path / "camera.mp4",
    )

    assert "-rtsp_transport" not in command


def test_recording_manager_starts_and_stops_recording(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    with sessions() as db:
        camera = Camera(
            name="Test Camera",
            location="Test Room",
            description="Test",
            stream_type="rtsp",
            stream_url="rtsp://camera.local/stream",
            is_active=True,
            created_by=uuid4(),
        )
        db.add(camera)
        db.commit()
        db.refresh(camera)
        camera_id = camera.id

    monkeypatch.setattr("app.workers.recording_manager.can_start_recording", lambda: True)
    monkeypatch.setattr("app.workers.recording_manager.get_storage_path", lambda: tmp_path)
    monkeypatch.setattr(stream_service, "get_ffmpeg_binary", lambda: "ffmpeg-test")
    monkeypatch.setattr(
        "app.workers.recording_manager.validate_recording_file",
        lambda _: True,
    )

    class FakeProcess:
        def __init__(self, command, **kwargs):
            self.command = command
            self.finished = Event()
            self.stdin = self
            self.returncode = None
            Path(command[-1]).write_bytes(b"video")

        def write(self, value):
            assert value == b"q\n"
            self.finished.set()

        def flush(self):
            return None

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            self.finished.wait(timeout)
            self.returncode = 0
            return 0

        def terminate(self):
            self.returncode = 1

        def kill(self):
            self.returncode = -9

    manager = RecordingManager(sessions, FakeProcess)
    with sessions() as db:
        camera = db.get(Camera, camera_id)
        recording = manager.start(camera)
        recording_id = recording.id

    assert manager.is_recording(camera_id) is True
    assert manager.stop(camera_id) is True

    with sessions() as db:
        saved = db.get(Recording, recording_id)
        assert saved is not None
        assert saved.status == "completed"
        assert saved.file_size_bytes == 5

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_recording_manager_enforces_four_concurrent_processes(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    with sessions() as db:
        cameras = [
            Camera(
                name=f"Camera {index}",
                location="Test Room",
                description="Test",
                stream_type="rtsp",
                stream_url=f"rtsp://camera.local/{index}",
                is_active=True,
                created_by=uuid4(),
            )
            for index in range(5)
        ]
        db.add_all(cameras)
        db.commit()
        camera_ids = [camera.id for camera in cameras]

    monkeypatch.setattr("app.workers.recording_manager.can_start_recording", lambda: True)
    monkeypatch.setattr("app.workers.recording_manager.get_storage_path", lambda: tmp_path)
    monkeypatch.setattr(stream_service, "get_ffmpeg_binary", lambda: "ffmpeg-test")
    monkeypatch.setattr(
        "app.workers.recording_manager.validate_recording_file",
        lambda _: True,
    )

    class FakeProcess:
        def __init__(self, command, **kwargs):
            self.finished = Event()
            self.stdin = self
            self.returncode = None
            Path(command[-1]).write_bytes(b"video")

        def write(self, value):
            assert value == b"q\n"
            self.returncode = 0
            self.finished.set()

        def flush(self):
            return None

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            if not self.finished.wait(timeout):
                raise TimeoutError
            return self.returncode

        def terminate(self):
            self.returncode = 1
            self.finished.set()

        def kill(self):
            self.returncode = -9
            self.finished.set()

    manager = RecordingManager(
        sessions,
        FakeProcess,
        max_concurrent_recordings=4,
    )

    with sessions() as db:
        for camera_id in camera_ids[:4]:
            manager.start(db.get(Camera, camera_id))

        with pytest.raises(ValueError, match="maximum of 4"):
            manager.start(db.get(Camera, camera_ids[4]))

    assert len(manager.active_recordings()) == 4

    assert manager.begin_camera_deletion(camera_ids[0]) is True
    with sessions() as db:
        with pytest.raises(ValueError, match="being deleted"):
            manager.start(db.get(Camera, camera_ids[0]))

        manager.end_camera_deletion(camera_ids[0])
        manager.start(db.get(Camera, camera_ids[0]))

    assert len(manager.active_recordings()) == 4
    manager.stop_all()

    assert manager.active_recordings() == []

    Base.metadata.drop_all(engine)
    engine.dispose()



def test_recording_manager_marks_invalid_mp4_as_failed(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    output_path = tmp_path / "invalid.mp4"
    output_path.write_bytes(b"not a valid video container")

    with sessions() as db:
        recording = Recording(
            camera_id=None,
            camera_name_snapshot="Test Camera",
            file_name=output_path.name,
            file_path=str(output_path),
            status="recording",
            started_at=datetime.now(UTC),
            duration_seconds=0,
            file_size_bytes=0,
        )
        db.add(recording)
        db.commit()
        recording_id = recording.id

    monkeypatch.setattr(
        "app.workers.recording_manager.validate_recording_file",
        lambda _: False,
    )

    class FinishedProcess:
        def wait(self):
            return 0

    manager = RecordingManager(sessions)
    manager._monitor(
        uuid4(),
        FinishedProcess(),
        recording_id,
        time.monotonic() - 3,
        output_path,
    )

    with sessions() as db:
        saved = db.get(Recording, recording_id)
        assert saved is not None
        assert saved.status == "failed"
        assert saved.file_size_bytes == len(b"not a valid video container")

    Base.metadata.drop_all(engine)
    engine.dispose()


def test_validate_recording_file_requires_video_and_positive_duration(
    monkeypatch,
    tmp_path,
):
    output_path = tmp_path / "valid.mp4"
    output_path.write_bytes(b"video")

    monkeypatch.setattr(stream_service, "get_ffprobe_binary", lambda: "ffprobe-test")
    monkeypatch.setattr(
        stream_service.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout='{"streams":[{"codec_type":"video","duration":"2.5"}],"format":{}}',
        ),
    )

    assert stream_service.validate_recording_file(output_path) is True

    monkeypatch.setattr(
        stream_service.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=0,
            stdout='{"streams":[{"codec_type":"audio","duration":"2.5"}],"format":{}}',
        ),
    )

    assert stream_service.validate_recording_file(output_path) is False



def test_recording_manager_keeps_failed_row_when_ffmpeg_cannot_start(
    monkeypatch,
    tmp_path,
):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    with sessions() as db:
        camera = Camera(
            name="Unavailable Camera",
            location="Test Room",
            description="Test",
            stream_type="rtsp",
            stream_url="rtsp://camera.local/stream",
            is_active=True,
            created_by=uuid4(),
        )
        db.add(camera)
        db.commit()
        camera_id = camera.id

    monkeypatch.setattr("app.workers.recording_manager.can_start_recording", lambda: True)
    monkeypatch.setattr("app.workers.recording_manager.get_storage_path", lambda: tmp_path)
    monkeypatch.setattr(stream_service, "get_ffmpeg_binary", lambda: "ffmpeg-test")

    def fail_to_start(*args, **kwargs):
        raise OSError("FFmpeg could not start")

    manager = RecordingManager(sessions, fail_to_start)

    with sessions() as db:
        with pytest.raises(OSError, match="FFmpeg could not start"):
            manager.start(db.get(Camera, camera_id))

    with sessions() as db:
        failed = db.query(Recording).one()
        assert failed.status == "failed"
        assert failed.ended_at is not None
        assert failed.file_size_bytes == 0

    Base.metadata.drop_all(engine)
    engine.dispose()



def test_camera_deletion_lock_is_released_when_stop_raises(monkeypatch):
    manager = RecordingManager()
    camera_id = uuid4()
    manager._processes[camera_id] = (None, uuid4(), 0.0)

    def fail_stop(_):
        raise OSError("process could not be stopped")

    monkeypatch.setattr(manager, "stop", fail_stop)

    assert manager.begin_camera_deletion(camera_id) is False
    assert camera_id not in manager._deleting_cameras


def test_ffmpeg_recording_diagnostics_redact_stream_credentials(caplog):
    camera_id = uuid4()
    stream = BytesIO(
        b"Failed to open http://viewer:secret@camera.local/video?password=secret"
    )

    RecordingManager._log_process_stderr(camera_id, stream)

    assert "secret" not in caplog.text
    assert "[credentials-redacted]" in caplog.text
    assert "[redacted]" in caplog.text
