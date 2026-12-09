import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.v1.auth import validate_csrf
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.services.camera_service import get_camera, user_can_access_camera
from app.workers.camera_monitor import camera_monitor
from app.workers.live_stream_manager import live_stream_manager

router = APIRouter(prefix="/api/cameras", tags=["Live Monitoring"])


def require_live_camera(db: Session, user: User, camera_id: uuid.UUID):
    camera = get_camera(db, camera_id)
    if camera is None or not user_can_access_camera(db, user, camera_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found.",
        )
    return camera


@router.post("/{camera_id}/live/start", status_code=status.HTTP_202_ACCEPTED)
def start_live_stream(
    camera_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)
    camera = require_live_camera(db, current_user, camera_id)

    camera_monitor.resume_auto_start(camera_id, "live")
    try:
        return live_stream_manager.start(camera)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    except (OSError, RuntimeError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The live stream could not be started. Check FFmpeg and the camera connection.",
        ) from None


@router.post("/{camera_id}/live/stop")
def stop_live_stream(
    camera_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_csrf(request)
    require_live_camera(db, current_user, camera_id)

    camera_monitor.suppress_auto_start(camera_id, "live")
    if not live_stream_manager.stop(camera_id):
        camera_monitor.resume_auto_start(camera_id, "live")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This camera does not have an active live stream.",
        )
    return {
        "camera_id": str(camera_id),
        "status": "stopped",
    }


@router.get("/{camera_id}/live/status")
def get_live_stream_status(
    camera_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_live_camera(db, current_user, camera_id)
    return live_stream_manager.get_status(camera_id)


@router.get("/{camera_id}/live/playlist.m3u8")
def get_live_stream_playlist(
    camera_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_live_camera(db, current_user, camera_id)
    playlist_path = live_stream_manager.get_playlist_path(camera_id)

    if playlist_path is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The live stream playlist is not ready yet.",
            headers={"Retry-After": "1"},
        )

    return FileResponse(
        path=playlist_path,
        media_type="application/vnd.apple.mpegurl",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Pragma": "no-cache",
        },
    )


@router.get("/{camera_id}/live/{segment_name}")
def get_live_stream_segment(
    camera_id: uuid.UUID,
    segment_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_live_camera(db, current_user, camera_id)
    segment_path = live_stream_manager.get_segment_path(camera_id, segment_name)

    if segment_path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Live stream segment not found.",
        )

    return FileResponse(
        path=segment_path,
        media_type="video/mp2t",
        headers={"Cache-Control": "no-store"},
    )
