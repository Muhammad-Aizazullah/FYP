import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.camera_permission import CameraPermission
from app.models.recording import Recording
from app.models.user import User
from app.models.video_frame_embedding import VideoFrameEmbedding

MANAGER_ROLES = {"main_admin", "admin"}


def search_video_frames(
    db: Session,
    user: User,
    query_embedding,
    limit: int = 20,
) -> list[dict]:
    try:
        import numpy as np
    except ImportError as exc:
        raise RuntimeError(
            "NumPy is not installed. Install the backend ai extra."
        ) from exc

    query = (
        select(VideoFrameEmbedding, Recording)
        .join(Recording, Recording.id == VideoFrameEmbedding.recording_id)
        .where(
            Recording.status == "completed",
            Recording.index_status == "completed",
        )
    )

    if user.role not in MANAGER_ROLES:
        query = query.join(
            CameraPermission,
            CameraPermission.camera_id == Recording.camera_id,
        ).where(CameraPermission.user_id == user.id)

    rows = db.execute(query).all()
    valid_rows = [
        (frame, recording)
        for frame, recording in rows
        if frame.embedding_dimension == int(query_embedding.shape[0])
        and len(frame.embedding) == frame.embedding_dimension * 4
    ]

    if not valid_rows:
        return []

    matrix = np.vstack(
        [
            np.frombuffer(frame.embedding, dtype=np.float32)
            for frame, _ in valid_rows
        ]
    )
    similarities = matrix @ query_embedding.astype(np.float32)
    ranked_indices = np.argsort(similarities)[::-1][:limit]

    results = []
    for index in ranked_indices:
        frame, recording = valid_rows[int(index)]
        results.append(
            {
                "frame_id": str(frame.id),
                "recording_id": str(recording.id),
                "camera_name": frame.camera_name_snapshot,
                "frame_timestamp_seconds": frame.frame_timestamp_seconds,
                "similarity": round(float(similarities[index]), 4),
                "started_at": recording.started_at,
                "duration_seconds": recording.duration_seconds,
                "preview_url": f"/api/search/frames/{frame.id}/preview",
                "playback_url": (
                    f"/api/recordings/{recording.id}/playback"
                    f"#t={frame.frame_timestamp_seconds}"
                ),
            }
        )

    return results


def get_search_index_status(db: Session, user: User) -> dict:
    base_query = select(Recording)

    if user.role not in MANAGER_ROLES:
        base_query = base_query.join(
            CameraPermission,
            CameraPermission.camera_id == Recording.camera_id,
        ).where(CameraPermission.user_id == user.id)

    completed_query = select(func.count()).select_from(
        base_query.where(Recording.status == "completed").subquery()
    )
    indexed_query = select(func.count()).select_from(
        base_query.where(
            Recording.status == "completed",
            Recording.index_status == "completed",
        ).subquery()
    )
    pending_query = select(func.count()).select_from(
        base_query.where(
            Recording.status == "completed",
            Recording.index_status.in_(["pending", "processing"]),
        ).subquery()
    )
    failed_query = select(func.count()).select_from(
        base_query.where(
            Recording.status == "completed",
            Recording.index_status == "failed",
        ).subquery()
    )

    frame_query = (
        select(func.count(VideoFrameEmbedding.id))
        .join(Recording, Recording.id == VideoFrameEmbedding.recording_id)
        .where(
            Recording.status == "completed",
            Recording.index_status == "completed",
        )
    )
    if user.role not in MANAGER_ROLES:
        frame_query = frame_query.join(
            CameraPermission,
            CameraPermission.camera_id == Recording.camera_id,
        ).where(CameraPermission.user_id == user.id)

    return {
        "completed_recordings": int(db.scalar(completed_query) or 0),
        "indexed_recordings": int(db.scalar(indexed_query) or 0),
        "pending_recordings": int(db.scalar(pending_query) or 0),
        "failed_recordings": int(db.scalar(failed_query) or 0),
        "indexed_frames": int(db.scalar(frame_query) or 0),
    }
