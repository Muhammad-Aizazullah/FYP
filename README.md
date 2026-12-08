
# EyeSecure

**AI-Powered Multi-Camera Video Investigation System**

EyeSecure is a CCTV investigation platform designed to transform passive surveillance footage into searchable and actionable visual information.

## Core Objectives

- Multi-camera management
- Live camera monitoring
- Video recording and playback
- Recording retention and storage management
- Role-based access control
- Security alerts and incident management
- Image-to-video semantic search
- AI-assisted video investigation

## Technology Stack

### Backend
- Python
- FastAPI
- SQLAlchemy
- PostgreSQL
- Alembic

### Frontend
- HTML
- CSS
- TypeScript
- Vite
- Jinja2

### AI and Video Processing
- OpenCV
- YOLO
- ByteTrack
- CLIP
- FAISS or Qdrant

## Project Structure

- `backend/` Backend application
- `frontend/` Frontend assets and TypeScript
- `deployment/` Deployment configuration
- `docs/` Technical documentation
- `scripts/` Utility scripts
- `storage/` Local media storage

## Development Status

Initial project structure and repository setup completed.

## Initial Main Admin Setup

After configuring the backend environment and applying database migrations, run the bootstrap command from the repository root:

```powershell
python scripts/bootstrap_admin.py
```

The command prompts for the owner's name, email, and password. Password input is hidden and must satisfy the configured password policy. Bootstrap is allowed only when the users table is empty. It creates one active, verified `main_admin` account and refuses to run if any user already exists.

## Security

Never commit actual environment files, passwords, API keys, or other secrets.

## Team

EyeQ Tech

## Project

Final Year Project, FAST-NUCES
