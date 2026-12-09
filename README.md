# EyeSecure

**AI-Powered Multi-Camera Video Investigation System**

EyeSecure is a local-first CCTV monitoring and video investigation platform. Its current working features include user and camera management, live camera monitoring, video recording and playback, storage controls, incidents, and in-app notifications.

The project is being developed by **EyeQ Tech** as a Final Year Project at **FAST-NUCES**.

## Project status

The repository contains a working application foundation and the implemented features listed below. The AI investigation pipeline is still under development. Do not treat planned AI features as production-ready.

### Technology stack

| Area | Technology |
|---|---|
| Backend API | Python 3.11+, FastAPI |
| Database | PostgreSQL, SQLAlchemy 2.x |
| Database migrations | Alembic |
| Frontend | TypeScript, HTML, CSS |
| Frontend build | Vite |
| Camera and recording pipeline | FFmpeg, FFprobe |
| Video/image processing foundation | OpenCV |
| Automated tests | Pytest |
| Local configuration | Environment variables in root `.env` |

The frontend is a TypeScript/Vite application served by FastAPI from the built frontend assets. Jinja2 is not the frontend rendering architecture.

## Use case implementation status

The following table uses the exact use-case names from the supplied Smart Surveillance System diagram. It reports the current repository implementation, not the intended final scope.

| # | Use case | Current status | Notes |
|---:|---|---|---|
| 1 | Manage Profile | **Implemented** | Profile details and password change are available. |
| 2 | Manage Camera | **Implemented** | Camera creation, viewing, editing, deletion, access permissions, live-stream and recording lifecycle are available. |
| 3 | Configure Security Rule | **Pending** | The Camera Rules page is currently a placeholder. |
| 4 | Input Query | **Pending** | The Video Search page is currently a placeholder and does not yet accept investigation queries. |
| 5 | Specific Search Camera | **Pending** | Camera-specific semantic search is not implemented. |
| 6 | Global Search | **Pending** | Cross-camera semantic search is not implemented. |
| 7 | Monitor Live Feed | **Implemented** | Live monitoring and camera stream controls are present. Actual camera compatibility and reconnect behavior must be validated with the target devices. |
| 8 | Detect Anomaly | **Pending** | Automated anomaly detection and the YOLO/ByteTrack inference pipeline are not implemented. |
| 9 | Trigger Alert | **Pending** | Automatic alert triggering and external alert-device integration are not implemented. |
| 10 | Get Notified | **Implemented** | In-app notifications, unread counts, and read/read-all actions are available. Automatic anomaly-to-device notification flow is pending. |
| 11 | ViewIncident | **Partially implemented** | Incident records can be listed and filtered by Open, Solved, All, and camera. Automatic incident creation from AI detections is pending. |

**Current diagram progress:** 4 of 11 use cases are implemented, 1 is partially implemented, and 6 are pending. This is a feature-status count, not a project-completion percentage.

### Relationship status from the diagram

- `Manage Camera` includes `Configure Security Rule`: pending.
- `Manage Camera` includes `Input Query`: pending.
- `Monitor Live Feed` includes `Detect Anomaly`: pending.
- `Detect Anomaly` includes `Trigger Alert`: pending.
- `Trigger Alert` includes `Get Notified`: pending as an automated flow.
- `Specific Search Camera` extends `Input Query`: pending.
- `Global Search` extends `Input Query`: pending.

The Admin and Security Operator workflows are supported by the current account roles and permissions to the extent of the implemented pages and APIs. The external Alert Device integration remains pending.

## Features currently available

- Sign-in, sign-out, session handling, and role-based access.
- Main Admin bootstrap and invited account activation.
- Password reset and password update with server-side password policy validation.
- User invitations and user status management.
- Camera management and camera-to-operator access assignment.
- Live camera streams and FFmpeg-based recording.
- Recording history, preview, download, retention, and storage configuration.
- Storage-capacity validation against actual available disk space.
- Incident listing with Open, Solved, and All views.
- In-app notifications and read/unread management.
- Audit/activity logging.

## Requirements for a local Windows setup

Install these before starting:

1. **Python 3.11 or newer**
2. **PostgreSQL 16** (or a compatible supported PostgreSQL installation)
3. **Node.js and npm** (Node.js 20 LTS is recommended)
4. **FFmpeg and FFprobe**, both available through your Windows PATH
5. **Git**

Check that the commands are available in PowerShell:

```powershell
py --version
node --version
npm --version
git --version
ffmpeg -version
ffprobe -version
```

If FFmpeg or FFprobe is not recognized, install an appropriate Windows FFmpeg build and add its `bin` directory to PATH. Restart PowerShell after changing PATH.

## First-time local setup (Windows PowerShell)

Run these commands from the folder where you want the project:

### 1. Clone the repository

```powershell
git clone https://github.com/Muhammad-Aizazullah/FYP.git
cd FYP
```

### 2. Create and activate the Python environment

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e "backend[dev]"
```

If PowerShell blocks activation, allow scripts for the current PowerShell process and activate again:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 3. Create the PostgreSQL database

Start the PostgreSQL service. Using pgAdmin or the PostgreSQL command line, create a database named:

```sql
CREATE DATABASE eyesecure;
```

The database user must have permission to connect to and modify this database. The example connection string uses the local `postgres` user. Change it if your PostgreSQL username or password is different.

### 4. Configure environment variables

Create your local environment file:

```powershell
Copy-Item .env.example .env
notepad .env
```

At minimum, check these values in `.env`:

```dotenv
APP_NAME=EyeSecure
APP_ENV=development
APP_DEBUG=true
APP_SECRET_KEY=replace_with_a_secure_random_secret
DATABASE_URL=postgresql+psycopg://postgres:YOUR_POSTGRES_PASSWORD@localhost:5432/eyesecure
STORAGE_PATH=storage
MAX_STORAGE_GB=100
STORAGE_RESERVE_GB=5
RECORDING_RETENTION_DAYS=14
FFMPEG_BINARY=ffmpeg
FFPROBE_BINARY=ffprobe
FRONTEND_ORIGIN=http://localhost:8000
```

Generate a local secret key with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy the generated value into `APP_SECRET_KEY`. Replace `YOUR_POSTGRES_PASSWORD` with the password for your local PostgreSQL user. Keep `.env` private. Never commit it.

### 5. Apply database migrations

Run from the repository root with the virtual environment activated:

```powershell
alembic -c backend/alembic.ini upgrade head
```

### 6. Create the first Main Admin account

```powershell
python scripts/bootstrap_admin.py
```

Enter the requested name, email, and password. The password is entered without being displayed. This bootstrap command only works while the users table is empty. It does not reset or replace an existing account.

### 7. Install frontend dependencies and build the frontend

```powershell
cd frontend
npm ci
npm run build
cd ..
```

The production frontend files are generated in the build output directory used by FastAPI. Re-run `npm run build` after frontend source changes before testing through FastAPI.

### 8. Start EyeSecure

Run from the repository root:

```powershell
python -m uvicorn app.main:app --app-dir backend --reload
```

Open the application:

- Application: http://127.0.0.1:8000
- Health check: http://127.0.0.1:8000/health
- Readiness check: http://127.0.0.1:8000/health/ready
- API documentation: http://127.0.0.1:8000/docs

Keep the terminal window open while using the application. Press `Ctrl+C` to stop the local server.

## Email configuration

Invitation and password-reset email delivery requires working SMTP credentials. Configure the SMTP variables in the root `.env` file:

- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `SMTP_FROM_EMAIL`

Do not commit SMTP credentials. In a local development setup without SMTP, the user-invitation flow can return an invitation URL for manual testing. Password-reset email delivery requires SMTP to be configured.

## Running tests

With the virtual environment activated, run backend tests from the repository root:

```powershell
python -m pytest backend/tests -q
```

Build and type-check the frontend:

```powershell
cd frontend
npm run type-check
npm run build
cd ..
```

Some integration tests require a working local test configuration. Passing automated tests does not replace testing real cameras, FFmpeg recording, playback, or network reconnect behavior.

## Camera and recording notes

- Add a camera using a stream URL reachable from the computer running EyeSecure.
- A phone camera-streaming app or an RTSP camera can be used for local testing if it exposes a compatible stream URL.
- Confirm that Windows Firewall and the Wi-Fi network allow the laptop to reach the camera device.
- FFmpeg and FFprobe must be available to the backend process.
- Recordings are stored under the configured `STORAGE_PATH` (default: `storage/`).
- Keep the storage directory and database persistent. Do not delete recording folders while testing.
- Camera hardware, reconnect behavior, MP4 preview, and download playback must be verified on the actual target devices.

## Repository structure

```text
FYP/
├── backend/
│   ├── alembic/             Database migrations
│   ├── app/
│   │   ├── api/v1/          FastAPI routes
│   │   ├── core/            Configuration, security, sessions
│   │   ├── models/          SQLAlchemy models
│   │   ├── schemas/         Pydantic schemas
│   │   ├── services/        Application services
│   │   └── workers/         Camera, recording and storage workers
│   └── tests/               Backend automated tests
├── frontend/
│   ├── assets/              Public assets, including images/logo.png
│   └── src/
│       ├── css/             Styles
│       └── js/              TypeScript application modules
├── scripts/                 Local administration utilities
├── deployment/              Docker deployment configuration
├── docs/                    Architecture and technical documentation
├── storage/                 Local recording storage (do not commit recordings)
├── .env.example             Environment variable template
└── README.md
```

## Security and local data

- Never commit `.env`, passwords, SMTP credentials, API keys, or private camera stream credentials.
- Do not commit local recordings or generated media from `storage/`.
- Use a unique secret key outside disposable development environments.
- Use HTTPS, secure cookies, production secrets, and a protected database for deployment.
- Keep database backups and recording backups.
- The local development configuration is not a production deployment configuration.

## Planned work

The remaining diagram work includes security-rule configuration, query-based investigation, camera-specific and global semantic search, automated anomaly detection, alert triggering, and external alert-device integration. These features must be implemented and tested before they are described as complete.

## Team and project

**Team:** EyeQ Tech  
**Project:** Final Year Project, FAST-NUCES  
**Title:** EyeSecure: AI-Powered Multi-Camera Video Investigation System
