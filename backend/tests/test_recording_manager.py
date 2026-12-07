from pathlib import Path
from threading import Event
from uuid import uuid4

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
        "app.workers.recording_manager.is_valid_recording_file",
        lambda file_path: True,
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


def test_recording_manager_enforces_four_process_limit(monkeypatch, tmp_path):
    engine = create_engine(
        "sqlite+pysqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)

    camera_ids = []
    with sessions() as db:
        for index in range(5):
            camera = Camera(
                name=f"Camera {index}",
                location="Test Room",
                description="Test",
                stream_type="rtsp",
                stream_url=f"rtsp://camera{index}.local/stream",
                is_active=True,
                created_by=uuid4(),
            )
            db.add(camera)
            db.flush()
            camera_ids.append(camera.id)
        db.commit()

    monkeypatch.setattr("app.workers.recording_manager.can_start_recording", lambda: True)
    monkeypatch.setattr("app.workers.recording_manager.get_storage_path", lambda: tmp_path)
    monkeypatch.setattr(stream_service, "get_ffmpeg_binary", lambda: "ffmpeg-test")

    class FakeProcess:
        def __init__(self, command, **kwargs):
            self.finished = Event()
            self.stdin = self
            self.returncode = None
            Path(command[-1]).write_bytes(b"video")

        def write(self, value):
            self.finished.set()

        def flush(self):
            return None

        def poll(self):
            return self.returncode

        def wait(self, timeout=None):
            if not self.finished.wait(timeout):
                raise TimeoutError
            self.returncode = 0
            return 0

        def terminate(self):
            self.returncode = 1
            self.finished.set()

        def kill(self):
            self.returncode = -9
            self.finished.set()

    manager = RecordingManager(sessions, FakeProcess, max_concurrent_recordings=4)
    for camera_id in camera_ids[:4]:
        with sessions() as db:
            manager.start(db.get(Camera, camera_id))

    with sessions() as db:
        try:
            manager.start(db.get(Camera, camera_ids[4]))
        except ValueError as exc:
            assert "maximum of 4" in str(exc)
        else:
            raise AssertionError("A fifth recording process should be rejected.")

    assert len(manager.active_recordings()) == 4
    manager.stop_all()
    Base.metadata.drop_all(engine)
    engine.dispose()

