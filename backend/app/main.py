import logging
import os
from contextlib import asynccontextmanager
from http.cookies import SimpleCookie
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api.v1.audit import router as audit_router
from app.api.v1.auth import router as auth_router
from app.api.v1.camera_health import router as camera_health_router
from app.api.v1.cameras import router as cameras_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.incidents import router as incidents_router
from app.api.v1.live_streams import router as live_streams_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.recordings import router as recordings_router
from app.api.v1.storage import router as storage_router
from app.api.v1.system_settings import router as system_settings_router
from app.api.v1.users import router as users_router
from app.core.config import get_settings
from app.core.sessions import get_active_session
from app.db.session import SessionLocal
from app.models.audit import AuditLog
from app.models.user import User
from app.services.recovery_service import recover_interrupted_recordings
from app.services.storage_service import get_storage_path
from app.workers.camera_monitor import camera_monitor
from app.workers.live_stream_manager import live_stream_manager
from app.workers.recording_manager import recording_manager
from app.workers.retention_worker import retention_worker
from app.workers.storage_monitor import storage_monitor

settings = get_settings()
logger = logging.getLogger(__name__)
FRONTEND_DIST = Path(__file__).resolve().parent / "static" / "dist"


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
        live_stream_manager.stop_all()


app = FastAPI(
    title=settings.app_name,
    debug=settings.app_debug,
    lifespan=lifespan,
)


@app.middleware("http")
async def record_activity(request, call_next):
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return await call_next(request)

    path = request.url.path
    if not path.startswith("/api/") or path.startswith("/api/audit-logs"):
        return await call_next(request)

    session_factory = getattr(app.state, "audit_session_factory", SessionLocal)
    actor = None

    try:
        token = request.cookies.get(settings.session_cookie_name)
        if token:
            with session_factory() as db:
                active_session = get_active_session(db, token)
                if active_session is not None:
                    user = db.get(User, active_session.user_id)
                    if user is not None and user.is_active and user.is_verified:
                        actor = {
                            "id": user.id,
                            "name": user.full_name,
                            "email": user.email,
                            "role": user.role,
                        }
    except Exception:
        logger.exception("Could not resolve the actor for an activity log entry.")

    response = await call_next(request)

    if actor is None and path == "/api/auth/login" and response.status_code < 400:
        try:
            cookies = SimpleCookie()
            for cookie_header in response.headers.getlist("set-cookie"):
                cookies.load(cookie_header)
            session_cookie = cookies.get(settings.session_cookie_name)
            if session_cookie is not None:
                with session_factory() as db:
                    active_session = get_active_session(db, session_cookie.value)
                    if active_session is not None:
                        user = db.get(User, active_session.user_id)
                        if user is not None and user.is_active and user.is_verified:
                            actor = {
                                "id": user.id,
                                "name": user.full_name,
                                "email": user.email,
                                "role": user.role,
                            }
        except Exception:
            logger.exception("Could not resolve the actor for a successful login event.")

    if actor is None or response.status_code >= 400:
        return response

    segments = [part for part in path.strip("/").split("/") if part]
    resource_type = segments[1] if len(segments) > 1 else "system"
    operation = {
        "POST": "CREATE",
        "PUT": "UPDATE",
        "PATCH": "UPDATE",
        "DELETE": "DELETE",
    }[request.method]

    if path == "/api/auth/login":
        operation = "LOGIN"
    elif request.method == "POST" and len(segments) > 2:
        operation = segments[-1].replace("-", "_").upper()

    resource_id = next(
        (
            part
            for part in segments[2:]
            if len(part) == 36 and part.count("-") == 4
        ),
        request.query_params.get("camera_id"),
    )

    try:
        with session_factory() as db:
            db.add(
                AuditLog(
                    actor_id=actor["id"],
                    actor_name=actor["name"],
                    actor_email=actor["email"],
                    actor_role=actor["role"],
                    action=f"{resource_type}.{operation}",
                    resource_type=resource_type,
                    resource_id=resource_id,
                    method=request.method,
                    path=path[:500],
                    status_code=response.status_code,
                    ip_address=(request.client.host[:45] if request.client else None),
                    user_agent=request.headers.get("user-agent", "")[:500] or None,
                )
            )
            db.commit()
    except Exception:
        logger.exception("Could not persist an activity log entry.")

    return response


if (FRONTEND_DIST / "assets").is_dir():
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIST / "assets"),
        name="frontend-assets",
    )

app.mount(
    "/images",
    StaticFiles(directory=FRONTEND_DIST / "images", check_dir=False),
    name="brand-images",
)

app.include_router(auth_router)
app.include_router(audit_router)
app.include_router(users_router)
app.include_router(camera_health_router)
app.include_router(cameras_router)
app.include_router(dashboard_router)
app.include_router(live_streams_router)
app.include_router(recordings_router)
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
