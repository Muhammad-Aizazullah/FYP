# EyeSecure backend deployment

This deployment package runs the FastAPI backend and PostgreSQL. It does not deploy the frontend.

## Requirements

- A Linux host with Docker Engine and the Docker Compose plugin
- A persistent disk with enough capacity for PostgreSQL and CCTV recordings
- A domain with HTTPS terminated by a trusted reverse proxy or load balancer
- FFmpeg is included in the backend image
- RTSP camera network access from the host/container
- SMTP credentials if invitation and password-reset emails are required

## Configure

1. Copy the root `.env.example` to the repository root as `.env`, or create a root `.env` containing the variables shown in `.env.production.example`.
2. Set a unique `APP_SECRET_KEY` of at least 32 characters.
3. Set a long URL-safe `POSTGRES_PASSWORD`.
4. Set `FRONTEND_ORIGIN` to the exact HTTPS origin of the separately hosted frontend.
5. Configure SMTP values for production email delivery.
6. Ensure the host firewall exposes only HTTPS through the trusted reverse proxy. The API container is bound to localhost on port 8000.

## Start

From the repository root:

```sh
docker compose -f deployment/docker-compose.yml up -d --build
```

The container runs Alembic migrations before starting Uvicorn. Check readiness at `/health/ready`.

## Operational constraints

- Run exactly one backend container while the in-process camera, recording, storage, and retention workers are enabled. Do not horizontally scale this service without moving those workers to a coordinated singleton worker service.
- Keep the PostgreSQL and recording volumes persistent. Back up both database and recording storage.
- Configure the external HTTPS proxy with the host/domain and TLS certificate. The included Nginx snippet is an HTTP reverse-proxy example only; it does not provision TLS certificates.
- The host must be able to reach each RTSP camera. Browser live monitoring also depends on the required network paths and supported browser playback.
- Verify actual RTSP feeds, FFmpeg/FFprobe, recording retention, storage exhaustion/recovery, email delivery, and restore procedures on the target host before production use.
- The Docker build and CI checks do not prove camera connectivity or production readiness.
- Do not commit the real root `.env` file or production credentials.
