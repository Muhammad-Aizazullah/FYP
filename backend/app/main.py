import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.v1.auth import router as auth_router
from app.api.v1.camera_health import router as camera_health_router
from app.api.v1.cameras import router as cameras_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.detections import router as detections_router
from app.api.v1.incidents import router as incidents_router
from app.api.v1.live_streams import router as live_streams_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.recordings import router as recordings_router
from app.api.v1.search import router as search_router
from app.api.v1.storage import router as storage_router
from app.api.v1.system_settings import router as system_settings_router
from app.api.v1.users import router as users_router
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.recovery_service import recover_interrupted_recordings
from app.services.storage_service import get_storage_path
from app.workers.camera_monitor import camera_monitor
from app.workers.live_stream_manager import live_stream_manager
from app.workers.detection_worker import detection_worker
from app.workers.recording_index_worker import recording_index_worker
from app.workers.recording_manager import recording_manager
from app.workers.retention_worker import retention_worker
from app.workers.storage_monitor import storage_monitor

settings = get_settings()
FRONTEND_DIST = Path(__file__).resolve().parent / "static" / "dist"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    recording_manager.configure(SessionLocal)
    camera_monitor.configure(SessionLocal)
    retention_worker.configure(SessionLocal)
    storage_monitor.configure(SessionLocal)
    recording_index_worker.configure(SessionLocal)
    detection_worker.configure(SessionLocal)
    recording_index_worker.configure(SessionLocal)

    with SessionLocal() as db:
        recover_interrupted_recordings(db)

    camera_monitor.start()
    retention_worker.start()
    storage_monitor.start()
    recording_index_worker.start()
    detection_worker.start()
    recording_index_worker.start()

    try:
        yield
    finally:
        camera_monitor.stop()
        storage_monitor.stop()
        retention_worker.stop()
        detection_worker.stop()
        recording_index_worker.stop()
        recording_index_worker.stop()
        recording_manager.stop_all()
        live_stream_manager.stop_all()


app = FastAPI(
    title=settings.app_name,
    debug=settings.app_debug,
    lifespan=lifespan,
)

if (FRONTEND_DIST / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIST / "assets"),
        name="frontend-assets",
    )

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(cameras_router)
app.include_router(dashboard_router)
app.include_router(camera_health_router)
app.include_router(live_streams_router)
app.include_router(recordings_router)
app.include_router(search_router)
app.include_router(detections_router)
app.include_router(storage_router)
app.include_router(system_settings_router)
app.include_router(notifications_router)
app.include_router(incidents_router)


@app.get("/")
def root():
    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)

    return {
        "application": settings.app_name,
        "message": "EyeSecure API is running",
    }


@app.get("/health/ready")
def readiness_check():
    checks = {
        "database": "unavailable",
        "storage": "unavailable",
    }

    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        pass

    try:
        storage_path = get_storage_path()
        storage_path.mkdir(parents=True, exist_ok=True)
        if os.access(storage_path, os.W_OK):
            checks["storage"] = "writable"
    except OSError:
        pass

    ready = all(value in {"ok", "writable"} for value in checks.values())

    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not_ready",
            "checks": checks,
        },
    )


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": settings.app_name,
        "environment": settings.app_env,
    }


@app.get("/{full_path:path}")
def frontend_fallback(full_path: str):
    if full_path == "api" or full_path.startswith("api/") or full_path.startswith("health"):
        raise HTTPException(status_code=404, detail="Not found.")

    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)

    raise HTTPException(status_code=404, detail="Not found.")
