import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, Response, StreamingResponse
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user, validate_csrf
from app.core.passwords import verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.recording import (
    RecordingDeleteRequest,
    RecordingListResponse,
)
from app.services.camera_service import get_camera, user_can_access_camera
from app.services.recording_service import (
    get_recording,
    get_recordings,
    user_can_access_recording,
)
from app.services.storage_service import validate_storage_file_path
from app.workers.recording_manager import recording_manager

router = APIRouter(prefix="/api/recordings", tags=["Recordings"])

MANAGER_ROLES = {"main_admin", "admin"}


@router.post("/start", status_code=status.HTTP_202_ACCEPTED)
def start_recording(
    camera_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)
    camera = get_camera(db, camera_id)
    if camera is None or not user_can_access_camera(db, current_user, camera_id):
        raise HTTPException(status_code=404, detail="Camera not found.")
    try:
        recording = recording_manager.start(camera)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    except OSError:
        raise HTTPException(
            status_code=503,
            detail="Could not start the recording process.",
        ) from None
    return {
        "message": "Recording started.",
        "recording_id": str(recording.id),
        "camera_id": str(camera.id),
        "status": recording.status,
    }


@router.post("/stop/{camera_id}")
def stop_recording(
    camera_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)
    if get_camera(db, camera_id) is None or not user_can_access_camera(db, current_user, camera_id):
        raise HTTPException(status_code=404, detail="Camera not found.")
    if not recording_manager.stop(camera_id):
        raise HTTPException(status_code=409, detail="This camera is not currently recording.")
    return {"message": "Recording stopped."}


@router.get("/active")
def list_active_recordings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    active = recording_manager.active_recordings()
    if current_user.role in MANAGER_ROLES:
        return active
    from sqlalchemy import select

    from app.models.camera_permission import CameraPermission

    accessible = {
        str(camera_id)
        for camera_id in db.scalars(
            select(CameraPermission.camera_id).where(CameraPermission.user_id == current_user.id)
        ).all()
    }
    return [item for item in active if item["camera_id"] in accessible]


@router.get("", response_model=RecordingListResponse)
def list_recordings(
    camera_id: uuid.UUID | None = None,
    status: str | None = Query(default=None, max_length=20),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=422,
            detail="Invalid date range.",
        )

    items, total = get_recordings(
        db=db,
        user=current_user,
        camera_id=camera_id,
        status=status,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/{recording_id}/download")
def download_recording(
    recording_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recording = get_recording(db, recording_id)

    if recording is None:
        raise HTTPException(
            status_code=404,
            detail="Recording not found.",
        )

    if not user_can_access_recording(db, current_user, recording):
        raise HTTPException(
            status_code=404,
            detail="Recording not found.",
        )

    if recording.status != "completed":
        raise HTTPException(
            status_code=409,
            detail="Only completed recordings can be downloaded.",
        )

    try:
        file_path = validate_storage_file_path(recording.file_path)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Recording file not found.",
        ) from None

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Recording file not found.",
        )

    return FileResponse(
        path=file_path,
        media_type="video/mp4",
        filename=Path(recording.file_name).name,
    )



@router.get("/{recording_id}/playback")
def playback_recording(
    recording_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    range_header: str | None = Header(default=None, alias="Range"),
):
    recording = get_recording(db, recording_id)
    if recording is None or not user_can_access_recording(db, current_user, recording):
        raise HTTPException(status_code=404, detail="Recording not found.")
    if recording.status != "completed":
        raise HTTPException(status_code=409, detail="Only completed recordings can be played.")

    try:
        file_path = validate_storage_file_path(recording.file_path)
    except ValueError:
        raise HTTPException(status_code=404, detail="Recording file not found.") from None
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Recording file not found.")

    file_size = file_path.stat().st_size
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Type": "video/mp4",
    }
    start = 0
    end = file_size - 1
    response_status = status.HTTP_200_OK

    if range_header:
        if not range_header.startswith("bytes=") or "," in range_header:
            return Response(
                status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
                headers={"Content-Range": f"bytes */{file_size}", "Accept-Ranges": "bytes"},
            )
        try:
            range_value = range_header.removeprefix("bytes=").strip()
            first, last = range_value.split("-", 1)
            if first:
                start = int(first)
                end = int(last) if last else file_size - 1
            else:
                suffix_length = int(last)
                if suffix_length <= 0:
                    raise ValueError
                start = max(0, file_size - suffix_length)
            if start < 0 or start >= file_size or end < start:
                raise ValueError
            end = min(end, file_size - 1)
        except (ValueError, TypeError):
            return Response(
                status_code=status.HTTP_416_REQUESTED_RANGE_NOT_SATISFIABLE,
                headers={"Content-Range": f"bytes */{file_size}", "Accept-Ranges": "bytes"},
            )
        response_status = status.HTTP_206_PARTIAL_CONTENT
        headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"

    content_length = max(0, end - start + 1)
    headers["Content-Length"] = str(content_length)

    def stream_file():
        with file_path.open("rb") as media:
            media.seek(start)
            remaining = content_length
            while remaining:
                chunk = media.read(min(1024 * 1024, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk

    return StreamingResponse(
        stream_file(),
        status_code=response_status,
        headers=headers,
        media_type="video/mp4",
    )


@router.delete("/{recording_id}")
def delete_recording(
    recording_id: uuid.UUID,
    payload: RecordingDeleteRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)

    if current_user.role not in MANAGER_ROLES:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to delete recordings.",
        )

    if not verify_password(
        payload.current_password,
        current_user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )

    recording = get_recording(db, recording_id)

    if recording is None:
        raise HTTPException(
            status_code=404,
            detail="Recording not found.",
        )

    if recording.status == "recording":
        raise HTTPException(
            status_code=409,
            detail="An active recording cannot be deleted.",
        )

    try:
        file_path = validate_storage_file_path(recording.file_path)
    except ValueError:
        raise HTTPException(
            status_code=404,
            detail="Recording file not found.",
        ) from None

    if not file_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Recording file not found.",
        )

    staged_path = file_path.with_name(
        f".{file_path.name}.{uuid.uuid4().hex}.deleting"
    )
    try:
        file_path.replace(staged_path)
    except OSError:
        raise HTTPException(
            status_code=500,
            detail="Could not stage the recording file for deletion.",
        ) from None

    db.delete(recording)
    try:
        db.commit()
    except Exception:
        db.rollback()
        try:
            if staged_path.exists():
                staged_path.replace(file_path)
        except OSError:
            pass
        raise

    try:
        staged_path.unlink(missing_ok=True)
    except OSError:
        pass

    return {"message": "Recording deleted successfully."}
