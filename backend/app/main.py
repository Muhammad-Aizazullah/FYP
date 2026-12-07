import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1.auth import router as auth_router
from app.api.v1.camera_health import router as camera_health_router
from app.api.v1.cameras import router as cameras_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.incidents import router as incidents_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.recordings import router as recordings_router
from app.api.v1.storage import router as storage_router
from app.api.v1.system_settings import router as system_settings_router
from app.api.v1.users import router as users_router
from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.recovery_service import recover_interrupted_recordings
from app.services.storage_service import get_storage_path
from app.workers.camera_monitor import camera_monitor
from app.workers.recording_manager import recording_manager
from app.workers.retention_worker import retention_worker
from app.workers.storage_monitor import storage_monitor

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    recording_manager.configure(SessionLocal)
    camera_monitor.configure(SessionLocal)
    retention_worker.configure(SessionLocal)
    storage_monitor.configure(SessionLocal)

    with SessionLocal() as db:
        recover_interrupted_recordings(db)

    camera_monitor.start()
    retention_worker.start()
    storage_monitor.start()

    try:
        yield
    finally:
        camera_monitor.stop()
        storage_monitor.stop()
        retention_worker.stop()
        recording_manager.stop_all()


app = FastAPI(
    title=settings.app_name,
    debug=settings.app_debug,
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(cameras_router)
app.include_router(dashboard_router)
app.include_router(camera_health_router)
app.include_router(recordings_router)
app.include_router(storage_router)
app.include_router(system_settings_router)
app.include_router(notifications_router)
app.include_router(incidents_router)


@app.get("/")
def root():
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
