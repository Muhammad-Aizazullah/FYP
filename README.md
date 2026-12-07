# EyeSecure

**AI-Powered Multi-Camera Video Investigation System**

EyeSecure is a CCTV investigation platform designed to turn passive surveillance footage into searchable and actionable visual information.

## Technology Stack

### Backend
- Python and FastAPI
- SQLAlchemy 2.x and PostgreSQL
- Pydantic v2 and Alembic
- FFmpeg for recording and playback
- Background camera, storage, and retention workers

### Frontend
- TypeScript
- Vite
- HTML and CSS
- Same-origin API requests with CSRF protection

### Optional Local AI and Video Investigation
- OpenCV
- YOLO object detection and ByteTrack tracking on completed recordings
- CLIP image-to-video and text-to-video semantic search
- NumPy cosine-similarity ranking over PostgreSQL-stored embeddings

## Implemented application areas

### Backend
- Authentication, secure sessions, CSRF validation, and password policy
- Password change and one-time password reset email flow
- User invitations and account status management
- Camera management, operator permissions, camera health monitoring, and authenticated HLS live streaming
- Recording start/stop, archive, playback, and downloads
- Storage quota, reserve capacity, retention cleanup, and recovery
- Optional local CLIP frame indexing with text-to-video and image-to-video semantic search
- Optional YOLO and ByteTrack analysis of completed recordings, with permission-filtered detection event history
- Storage incidents, user notifications, and access-scoped incident visibility
- Dashboard summary and read-only system settings
- Liveness and database/storage readiness endpoints

### Frontend
- Login, forgot password, reset password, and invitation acceptance
- Dashboard with real backend statistics
- Camera list, connection health, camera creation, recording controls, and HLS live monitoring
- Recording archive with preview and download
- Storage capacity and retention management with manual cleanup for managers
- Semantic search by natural-language description or reference image, with permission-filtered frame results
- Object detection history with class/camera filters and links to matching recording timestamps
- Notifications and active incidents
- User management and invitations
- Profile password change and read-only system settings

## Current development boundary

The CCTV management, recording, live monitoring, semantic search, and completed-recording object tracking workflows are implemented with automated CI verification. CLIP and YOLO runtimes remain optional and disabled by default. Live-feed object detection, rule-based incident generation from detections, and the final multi-camera investigation workflow remain separate development work.

## Repository structure

- `backend/` FastAPI application, database models, migrations, services, and tests
- `frontend/` TypeScript and Vite application
- `deployment/` Deployment configuration
- `docs/` Technical documentation
- `scripts/` Utility scripts
- `storage/` Local recording media

## Local frontend integration

The Vite development server uses `http://127.0.0.1:5173` and proxies `/api` and `/health` requests to the backend. Configure `FRONTEND_ORIGIN` to match the browser origin and `API_PROXY_TARGET` to the backend address in the local environment.

## AI setup

Local semantic search and object tracking are optional. See [Semantic search](docs/semantic-search.md) and [YOLO object detection](docs/object-detection.md) for dependencies and environment settings. Model inference runs locally; model weights may need to be downloaded once before offline use.

## Email delivery

SMTP is used for production account invitations and password reset links. Configure the SMTP variables and verified sender domain before production email testing. See [Email delivery and readiness](docs/email-delivery-and-readiness.md).

## Verification

GitHub Actions includes backend migration, Ruff, and pytest checks, plus frontend TypeScript and production build checks. Live stream process coordination is process-local, so production currently requires a single API worker.

## Security

Never commit actual environment files, passwords, API keys, SMTP credentials, or other secrets. Use `.env.example` as the configuration reference.

## Team

EyeQ Tech

## Project

Final Year Project, FAST-NUCES
