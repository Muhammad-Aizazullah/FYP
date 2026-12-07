from datetime import UTC, datetime
from pathlib import Path
import uuid

import numpy as np

from app.models.recording import Recording
from app.models.video_frame_embedding import VideoFrameEmbedding
from app.services import frame_index_service


def test_index_recording_extracts_frames_and_persists_embeddings(
    test_environment,
    tmp_path,
    monkeypatch,
):
    storage_root = tmp_path / "storage"
    storage_root.mkdir()
    media_file = storage_root / "recording.mp4"
    media_file.write_bytes(b"video")

    user = test_environment["users"]["admin"]
    recording = Recording(
        camera_id=None,
        camera_name_snapshot="Historical Camera",
        file_name="recording.mp4",
        file_path=str(media_file),
        status="completed",
        started_at=datetime.now(UTC),
        duration_seconds=20,
        file_size_bytes=5,
        index_status="pending",
        index_attempts=1,
    )
    with test_environment["session_factory"]() as db:
        db.add(recording)
        db.commit()
        recording_id = recording.id

    def fake_run(command, **_kwargs):
        output_pattern = Path(command[-1])
        output_pattern.parent.mkdir(parents=True, exist_ok=True)
        (output_pattern.parent / "frame_000001.jpg").write_bytes(b"frame-one")
        (output_pattern.parent / "frame_000002.jpg").write_bytes(b"frame-two")

        class Result:
            returncode = 0

        return Result()

    monkeypatch.setattr(frame_index_service, "get_storage_path", lambda: storage_root)
    monkeypatch.setattr(
        frame_index_service,
        "get_recording_index_path",
        lambda value: storage_root / "search-index" / str(value),
    )
    monkeypatch.setattr(
        frame_index_service,
        "validate_storage_file_path",
        lambda value: Path(value),
    )
    monkeypatch.setattr(frame_index_service, "get_ffmpeg_binary", lambda: "ffmpeg")
    monkeypatch.setattr(frame_index_service.subprocess, "run", fake_run)
    monkeypatch.setattr(
        frame_index_service.clip_embedding_service,
        "embed_images",
        lambda paths: np.asarray([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32),
    )

    count = frame_index_service.index_recording(
        test_environment["session_factory"],
        recording_id,
    )

    with test_environment["session_factory"]() as db:
        refreshed = db.get(Recording, recording_id)
        frames = db.query(VideoFrameEmbedding).filter_by(recording_id=recording_id).all()

        assert count == 2
        assert refreshed.index_status == "completed"
        assert refreshed.indexed_at is not None
        assert len(frames) == 2
        assert frames[0].embedding_dimension == 2
        assert Path(storage_root, frames[0].frame_relative_path).is_file()
        assert {frame.frame_timestamp_seconds for frame in frames} == {0, 10}
