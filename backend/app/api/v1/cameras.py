import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import validate_csrf
from app.core.passwords import verify_password
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.camera import Camera
from app.models.recording import Recording
from app.models.user import User
from app.schemas.camera import (
    CameraCreateRequest,
    CameraDeleteRequest,
    CameraPermissionResponse,
    CameraPermissionUpdateRequest,
    CameraResponse,
    CameraUpdateRequest,
)
from app.services.camera_service import (
    get_accessible_cameras,
    get_camera,
    get_camera_operator_ids,
    replace_camera_operators,
    user_can_access_camera,
)
from app.services.storage_service import validate_storage_file_path
from app.workers.camera_monitor import camera_monitor
from app.workers.live_stream_manager import live_stream_manager
from app.workers.recording_manager import recording_manager

router = APIRouter(prefix="/api/cameras", tags=["Camera Management"])

MANAGER_ROLES = {"main_admin", "admin"}


def require_camera_manager(user: User) -> None:
    if user.role not in MANAGER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to manage cameras.",
        )


def require_camera_access(
    db: Session,
    user: User,
    camera_id: uuid.UUID,
) -> Camera:
    camera = get_camera(db, camera_id)

    if camera is None or not user_can_access_camera(db, user, camera_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found.",
        )

    return camera


@router.get("", response_model=list[CameraResponse])
def list_cameras(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_accessible_cameras(db, current_user)


@router.post(
    "",
    response_model=CameraResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_camera(
    payload: CameraCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_csrf(request)
    require_camera_manager(current_user)

    camera = Camera(
        name=payload.name,
        location=payload.location,
        description=payload.description,
        stream_type=payload.stream_type,
        stream_url=payload.stream_url,
        created_by=current_user.id,
    )

    db.add(camera)
    db.commit()
    db.refresh(camera)
    camera_monitor.request_check()

    return camera


@router.get("/{camera_id}", response_model=CameraResponse)
def get_camera_details(
    camera_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return require_camera_access(db, current_user, camera_id)


@router.patch("/{camera_id}", response_model=CameraResponse)
def update_camera(
    camera_id: uuid.UUID,
    payload: CameraUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_csrf(request)
    require_camera_manager(current_user)

    camera = get_camera(db, camera_id)

    if camera is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found.",
        )

    changes = payload.model_dump(exclude_unset=True)

    if changes.get("stream_url") and changes["stream_url"] != camera.stream_url:
        if live_stream_manager.is_live(camera_id) and not live_stream_manager.stop(camera_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "The live view could not be restarted safely. "
                    "Camera details were not changed."
                ),
            )
        if recording_manager.is_recording(camera_id) and not recording_manager.stop(camera_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "The recording could not be finalized safely. "
                    "Camera details were not changed."
                ),
            )

    if changes.get("is_active") is False:
        if live_stream_manager.is_live(camera_id) and not live_stream_manager.stop(camera_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The live stream could not be stopped safely. Camera was not updated.",
            )
        if recording_manager.is_recording(camera_id) and not recording_manager.stop(camera_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The active recording could not be stopped safely. Camera was not updated.",
            )

    for field, value in changes.items():
        setattr(camera, field, value)

    db.commit()
    db.refresh(camera)
    camera_monitor.request_check()

    return camera


@router.put(
    "/{camera_id}/operators",
    response_model=CameraPermissionResponse,
)
def update_camera_operators(
    camera_id: uuid.UUID,
    payload: CameraPermissionUpdateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_csrf(request)
    require_camera_manager(current_user)

    camera = get_camera(db, camera_id)

    if camera is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found.",
        )

    try:
        operator_ids = replace_camera_operators(
            db,
            camera,
            payload.operator_ids,
        )
        db.commit()

    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    return {
        "camera_id": camera.id,
        "operator_ids": operator_ids,
    }


@router.get(
    "/{camera_id}/operators",
    response_model=CameraPermissionResponse,
)
def list_camera_operators(
    camera_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_camera_manager(current_user)

    camera = db.scalar(select(Camera).where(Camera.id == camera_id))

    if camera is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found.",
        )

    return {
        "camera_id": camera.id,
        "operator_ids": get_camera_operator_ids(db, camera_id),
    }


@router.delete("/{camera_id}")
def delete_camera(
    camera_id: uuid.UUID,
    payload: CameraDeleteRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    validate_csrf(request)
    require_camera_manager(current_user)

    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )

    camera = get_camera(db, camera_id)
    if camera is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera not found.",
        )

    if live_stream_manager.is_live(camera_id):
        live_stream_manager.stop(camera_id)
        if live_stream_manager.is_live(camera_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The live stream could not be stopped safely. Camera was not deleted.",
            )

    if recording_manager.is_recording(camera_id):
        recording_manager.stop(camera_id)
        if recording_manager.is_recording(camera_id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The active recording could not be stopped safely. Camera was not deleted.",
            )

    recordings = list(
        db.scalars(select(Recording).where(Recording.camera_id == camera_id)).all()
    )
    staged_files = []

    if not payload.preserve_recordings:
        try:
            for recording in recordings:
                try:
                    file_path = validate_storage_file_path(recording.file_path)
                except ValueError:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="A recording path is outside the configured storage directory.",
                    ) from None

                if file_path.is_file():
                    staged_path = file_path.with_name(
                        f".{file_path.name}.deleting-{uuid.uuid4().hex}"
                    )
                    file_path.replace(staged_path)
                    staged_files.append((file_path, staged_path))

            for recording in recordings:
                db.delete(recording)

            db.delete(camera)
            db.commit()
        except Exception:
            db.rollback()
            for original_path, staged_path in reversed(staged_files):
                if staged_path.exists():
                    staged_path.replace(original_path)
            raise

        for _, staged_path in staged_files:
            try:
                staged_path.unlink(missing_ok=True)
            except OSError:
                pass
    else:
        for recording in recordings:
            recording.camera_name_snapshot = recording.camera_name_snapshot or camera.name
            recording.camera_location_snapshot = (
                recording.camera_location_snapshot or camera.location
            )
            recording.camera_description_snapshot = (
                recording.camera_description_snapshot or camera.description
            )
            recording.camera_id = None
        db.delete(camera)
        db.commit()

    camera_monitor.clear_camera(camera_id)

    return {
        "message": "Camera deleted successfully.",
        "preserved_recordings": payload.preserve_recordings,
        "recordings_affected": len(recordings),
    }
