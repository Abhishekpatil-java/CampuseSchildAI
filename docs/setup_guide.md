# Setup Guide

See the root README for the full PowerShell quick start. Key details:

1. Install Python 3.11+ and Node.js LTS using approved system installers.
2. Copy `.env.example` to `.env`, set a private JWT secret, and keep it untracked.
3. Run `scripts/setup.cmd`. The Python environment is `backend/.venv`; frontend packages live in `frontend/node_modules`.
4. Run `scripts/download-model.cmd` to fetch and verify YOLO11n plus the pinned experimental fire/smoke and weapon-object weights. Review their licenses and limitations in `docs/ai_models.md`.
5. `scripts/start-backend.cmd` applies Alembic migrations then starts FastAPI at `127.0.0.1:8000`.
6. `scripts/start-frontend.cmd` starts Vite at `127.0.0.1:5173`.
7. Provision an administrator with `scripts/bootstrap-admin.cmd`; no default password is installed.

For PostgreSQL, install the database server independently and set `DATABASE_URL` to the `postgresql+psycopg` dialect in `.env`. Apply schema with `backend/.venv/Scripts/python.exe -m alembic -c backend/alembic.ini upgrade head` from the repository root. SQLite needs no server process.

Uploads are capped by `MAX_UPLOAD_MB` and stored under `storage/uploads`; candidate evidence is under `storage/evidence`. These paths are local prototype storage and need access controls, backup, retention, and encryption planning before deployment. The local rate limiter is process-memory-based and is not shared across workers.

Live camera support currently accepts RTSP/RTSPS only, requires the camera/phone to be reachable from the API host, and supports up to two concurrent streams per local process. For this local demo, camera URLs are stored as supplied but are not returned by the camera list API; keep the local database and host restricted. The web preview polls snapshots; it is not a guaranteed low-latency production video transport.
