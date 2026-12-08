import uuid
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.workers.live_stream_manager import LiveStreamManager


class FakeStdin:
    def __init__(self):
        self.written = b""

    def write(self, value):
        self.written += value

    def flush(self):
        return None


class FakeProcess:
    def __init__(self):
        self.stdin = FakeStdin()
        self.return_code = None
        self.terminated = False
        self.killed = False

    def poll(self):
        return self.return_code

    def wait(self, timeout=None):
        self.return_code = 0
        return 0

    def terminate(self):
        self.terminated = True
        self.return_code = -15

    def kill(self):
        self.killed = True
        self.return_code = -9


def make_camera():
    return SimpleNamespace(
        id=uuid.uuid4(),
        name="Test Camera",
        stream_url="rtsp://127.0.0.1:8554/live",
        is_active=True,
    )


def test_start_creates_hls_output_and_reports_starting_state(tmp_path):
    process = FakeProcess()
    manager = LiveStreamManager(
        popen_factory=lambda *_args, **_kwargs: process,
        command_builder=lambda url, output: ["ffmpeg", url, str(output)],
        output_root=tmp_path,
    )
    camera = make_camera()

    result = manager.start(camera)
    status = manager.get_status(camera.id)

    assert result["status"] == "starting"
    assert status["is_live"] is True
    assert status["playlist_ready"] is False
    assert Path(tmp_path, str(camera.id)).is_dir()


def test_live_stream_playlist_and_segment_paths_are_scoped(tmp_path):
    process = FakeProcess()
    manager = LiveStreamManager(
        popen_factory=lambda *_args, **_kwargs: process,
        command_builder=lambda _url, output: ["ffmpeg", str(output)],
        output_root=tmp_path,
    )
    camera = make_camera()
    manager.start(camera)

    output = tmp_path / str(camera.id)
    playlist = output / "index.m3u8"
    segment = output / "segment_00001.ts"
    playlist.write_text("#EXTM3U", encoding="utf-8")
    segment.write_bytes(b"segment")

    assert manager.get_playlist_path(camera.id) == playlist
    assert manager.get_segment_path(camera.id, "segment_00001.ts") == segment
    assert manager.get_segment_path(camera.id, "../index.m3u8") is None
    assert manager.get_segment_path(camera.id, "index.m3u8") is None


def test_stop_sends_graceful_quit_and_removes_temporary_files(tmp_path):
    process = FakeProcess()
    manager = LiveStreamManager(
        popen_factory=lambda *_args, **_kwargs: process,
        command_builder=lambda _url, output: ["ffmpeg", str(output)],
        output_root=tmp_path,
    )
    camera = make_camera()
    manager.start(camera)
    output = tmp_path / str(camera.id)
    (output / "index.m3u8").write_text("#EXTM3U", encoding="utf-8")

    assert manager.stop(camera.id) is True
    assert process.stdin.written == b"q\n"
    assert manager.is_live(camera.id) is False
    assert not output.exists()


def test_duplicate_live_stream_is_rejected(tmp_path):
    manager = LiveStreamManager(
        popen_factory=lambda *_args, **_kwargs: FakeProcess(),
        command_builder=lambda _url, output: ["ffmpeg", str(output)],
        output_root=tmp_path,
    )
    camera = make_camera()
    manager.start(camera)

    with pytest.raises(ValueError, match="already active"):
        manager.start(camera)


def test_concurrent_live_stream_limit_is_enforced(tmp_path):
    manager = LiveStreamManager(
        popen_factory=lambda *_args, **_kwargs: FakeProcess(),
        command_builder=lambda _url, output: ["ffmpeg", str(output)],
        max_concurrent_streams=1,
        output_root=tmp_path,
    )
    manager.start(make_camera())

    with pytest.raises(ValueError, match="maximum of 1"):
        manager.start(make_camera())


def test_inactive_camera_cannot_start_live_stream(tmp_path):
    manager = LiveStreamManager(
        popen_factory=lambda *_args, **_kwargs: FakeProcess(),
        command_builder=lambda _url, output: ["ffmpeg", str(output)],
        output_root=tmp_path,
    )
    camera = make_camera()
    camera.is_active = False

    with pytest.raises(ValueError, match="inactive"):
        manager.start(camera)


def test_exited_process_is_cleaned_up_on_status_check(tmp_path):
    process = FakeProcess()
    manager = LiveStreamManager(
        popen_factory=lambda *_args, **_kwargs: process,
        command_builder=lambda _url, output: ["ffmpeg", str(output)],
        output_root=tmp_path,
    )
    camera = make_camera()
    manager.start(camera)
    output = tmp_path / str(camera.id)
    process.return_code = 1

    status = manager.get_status(camera.id)

    assert status["is_live"] is False
    assert status["playlist_ready"] is False
    assert not output.exists()


def test_idle_live_stream_is_stopped_and_cleaned(tmp_path):
    process = FakeProcess()
    manager = LiveStreamManager(
        popen_factory=lambda *_args, **_kwargs: process,
        command_builder=lambda _url, output: ["ffmpeg", str(output)],
        output_root=tmp_path,
    )
    camera = make_camera()
    manager.start(camera)
    output = tmp_path / str(camera.id)
    process_entry = manager._processes[camera.id]
    manager._processes[camera.id] = (
        process_entry[0],
        process_entry[1],
        process_entry[2],
        0.0,
    )

    manager.stop_idle_streams(idle_timeout_seconds=1)

    assert process.stdin.written == b"q\n"
    assert manager.is_live(camera.id) is False
    assert not output.exists()


def test_ffmpeg_diagnostics_redact_stream_credentials(caplog):
    camera_id = uuid.uuid4()
    stream = BytesIO(
        b"Failed to open rtsp://viewer:secret@camera.local/live?token=secret"
    )

    LiveStreamManager._log_process_stderr(camera_id, stream)

    assert "secret" not in caplog.text
    assert "[credentials-redacted]" in caplog.text
    assert "[redacted]" in caplog.text
