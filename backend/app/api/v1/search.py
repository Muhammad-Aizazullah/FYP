import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.v1.auth import validate_csrf
from app.core.config import get_settings
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.recording import Recording
from app.models.user import User
from app.models.video_frame_embedding import VideoFrameEmbedding
from app.schemas.search import TextSearchRequest
from app.services.clip_service import clip_embedding_service
from app.services.recording_service import user_can_access_recording
from app.services.search_service import get_search_index_status, search_video_frames
from app.services.storage_service import get_storage_path, validate_storage_file_path

router = APIRouter(prefix="/api/search", tags=["Semantic Search"])
MANAGER_ROLES = {"main_admin", "admin"}
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


def require_ai_indexing() -> None:
    if not get_settings().ai_indexing_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local semantic search is disabled. Enable AI_INDEXING_ENABLED.",
        )


@router.get("/status")
def search_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = get_search_index_status(db, current_user)
    result["ai_enabled"] = get_settings().ai_indexing_enabled
    return result


@router.post("/text")
def search_by_text(
    payload: TextSearchRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)
    require_ai_indexing()

    try:
        embedding = clip_embedding_service.embed_text(payload.query.strip())
        results = search_video_frames(db, current_user, embedding, payload.limit)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from None

    return {
        "query_type": "text",
        "query": payload.query.strip(),
        "results": results,
    }


@router.post("/image")
async def search_by_image(
    request: Request,
    file: UploadFile = File(...),
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)
    require_ai_indexing()

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload a JPEG, PNG, or WebP image.",
        )

    maximum_bytes = get_settings().ai_max_upload_mb * 1024 * 1024
    image_bytes = await file.read(maximum_bytes + 1)
    if len(image_bytes) > maximum_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="The uploaded image exceeds the configured size limit.",
        )

    try:
        embedding = clip_embedding_service.embed_image_bytes(image_bytes)
        results = search_video_frames(db, current_user, embedding, limit)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from None
    except (OSError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The uploaded image could not be decoded.",
        ) from None
    finally:
        await file.close()

    return {
        "query_type": "image",
        "results": results,
    }


@router.get("/frames/{frame_id}/preview")
def preview_indexed_frame(
    frame_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    frame = db.get(VideoFrameEmbedding, frame_id)
    if frame is None:
        raise HTTPException(status_code=404, detail="Frame not found.")

    recording = db.get(Recording, frame.recording_id)
    if recording is None or not user_can_access_recording(db, current_user, recording):
        raise HTTPException(status_code=404, detail="Frame not found.")

    try:
        file_path = validate_storage_file_path(
            str(get_storage_path() / Path(frame.frame_relative_path))
        )
    except ValueError:
        raise HTTPException(status_code=404, detail="Frame image not found.") from None

    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Frame image not found.")

    return FileResponse(
        path=file_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "private, no-store"},
    )


@router.post("/reindex/{recording_id}", status_code=status.HTTP_202_ACCEPTED)
def request_recording_reindex(
    recording_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)
    require_ai_indexing()

    if current_user.role not in MANAGER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to reindex recordings.",
        )

    recording = db.get(Recording, recording_id)
    if recording is None:
        raise HTTPException(status_code=404, detail="Recording not found.")
    if recording.index_status == "processing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This recording is already being processed.",
        )
    if recording.status != "completed":
        raise HTTPException(status_code=409, detail="Only completed recordings can be indexed.")

    recording.index_status = "pending"
    recording.index_attempts = 0
    recording.index_error = None
    recording.indexed_at = None
    db.commit()

    return {
        "recording_id": str(recording_id),
        "index_status": "pending",
    }
