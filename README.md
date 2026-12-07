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

### Planned AI and Video Investigation
- OpenCV
- YOLO and ByteTrack
- CLIP image-to-video semantic search
- FAISS or Qdrant vector search

## Implemented application areas

### Backend
- Authentication, secure sessions, CSRF validation, and password policy
- Password change and one-time password reset email flow
- User invitations and account status management
- Camera management, operator permissions, camera health monitoring, and authenticated HLS live streaming
- Recording start/stop, archive, playback, and downloads
- Storage quota, reserve capacity, retention cleanup, and recovery
- Optional local CLIP frame indexing with text-to-video and image-to-video semantic search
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
- Notifications and active incidents
- User management and invitations
- Profile password change and read-only system settings

## Current development boundary

The core CCTV management and recording workflows are under implementation and automated CI verification. AI semantic search is now implemented as an optional local CLIP indexing/search workflow. Object tracking and the final multi-camera investigation workflow remain separate development work and are not represented as completed features.

## Repository structure

- `backend/` FastAPI application, database models, migrations, services, and tests
- `frontend/` TypeScript and Vite application
- `deployment/` Deployment configuration
- `docs/` Technical documentation
- `scripts/` Utility scripts
- `storage/` Local recording media

## Local frontend integration

The Vite development server uses `http://127.0.0.1:5173` and proxies `/api` and `/health` requests to the backend. Configure `FRONTEND_ORIGIN` to match the browser origin and `API_PROXY_TARGET` to the backend address in the local environment.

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
