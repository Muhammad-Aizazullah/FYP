import math
import shutil
import subprocess
import uuid
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.models.recording import Recording
from app.models.video_frame_embedding import VideoFrameEmbedding
from app.services.clip_service import clip_embedding_service
from app.services.storage_service import (
    get_recording_index_path,
    get_storage_path,
    validate_storage_file_path,
)
from app.services.stream_service import get_ffmpeg_binary

EMBEDDING_BATCH_SIZE = 16


def index_recording(
    session_factory: sessionmaker,
    recording_id: uuid.UUID,
) -> int:
    with session_factory() as db:
        recording = db.get(Recording, recording_id)
        if recording is None:
            return 0
        file_path = validate_storage_file_path(recording.file_path)
        if recording.status != "completed" or not file_path.is_file():
            raise ValueError("Only completed recordings with an available media file can be indexed.")

        duration_seconds = max(1, recording.duration_seconds)
        camera_id = recording.camera_id
        camera_name = recording.camera_name_snapshot

    settings = get_settings()
    interval = max(
        settings.ai_frame_interval_seconds,
        math.ceil(duration_seconds / settings.ai_max_frames_per_recording),
    )

    storage_root = get_storage_path()
    index_root = storage_root / "search-index"
    index_root.mkdir(parents=True, exist_ok=True)
    staging_directory = index_root / f".staging-{recording_id}-{uuid.uuid4().hex}"
    final_directory = get_recording_index_path(str(recording_id))
    staging_directory.mkdir(parents=True, exist_ok=False)

    command = [
        get_ffmpeg_binary(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostats",
        "-i",
        str(file_path),
        "-vf",
        f"fps=1/{interval},scale=640:-2",
        "-q:v",
        "4",
        "-vsync",
        "0",
        "-y",
        str(staging_directory / "frame_%06d.jpg"),
    ]

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=max(120, min(duration_seconds * 3, 7200)),
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError("FFmpeg could not extract frames from this recording.")

        frame_paths = sorted(staging_directory.glob("frame_*.jpg"))
        if not frame_paths:
            raise RuntimeError("No video frames could be extracted from this recording.")

        frame_rows = []
        for offset in range(0, len(frame_paths), EMBEDDING_BATCH_SIZE):
            batch_paths = frame_paths[offset : offset + EMBEDDING_BATCH_SIZE]
            embeddings = clip_embedding_service.embed_images(batch_paths)

            for batch_index, embedding in enumerate(embeddings):
                frame_index = offset + batch_index
                timestamp = frame_index * interval
                frame_rows.append(
                    {
                        "filename": batch_paths[batch_index].name,
                        "timestamp": timestamp,
                        "embedding": embedding.tobytes(),
                        "dimension": int(embedding.shape[0]),
                    }
                )

        if not frame_rows:
            raise RuntimeError("No frame embeddings were generated.")

        if final_directory.exists():
            shutil.rmtree(final_directory)
        staging_directory.replace(final_directory)

        try:
            with session_factory() as db:
                current_recording = db.get(Recording, recording_id)
                if current_recording is None:
                    shutil.rmtree(final_directory, ignore_errors=True)
                    return 0

                db.execute(
                    delete(VideoFrameEmbedding).where(
                        VideoFrameEmbedding.recording_id == recording_id
                    )
                )
                db.add_all(
                    [
                        VideoFrameEmbedding(
                            recording_id=recording_id,
                            camera_id=current_recording.camera_id,
                            camera_name_snapshot=current_recording.camera_name_snapshot,
                            frame_timestamp_seconds=item["timestamp"],
                            frame_relative_path=(
                                final_directory / item["filename"]
                            ).relative_to(storage_root).as_posix(),
                            embedding=item["embedding"],
                            embedding_dimension=item["dimension"],
                        )
                        for item in frame_rows
                    ]
                )
                current_recording.index_status = "completed"
                current_recording.index_error = None
                current_recording.indexed_at = datetime.now(UTC)
                db.commit()
        except Exception:
            shutil.rmtree(final_directory, ignore_errors=True)
            raise

        return len(frame_rows)
    finally:
        shutil.rmtree(staging_directory, ignore_errors=True)
