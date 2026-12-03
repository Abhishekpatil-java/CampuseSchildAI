# CampusShield AI: Project Documentation

This guide covers what CampusShield AI is, the components it is built from, how to run it on Windows, and how to use each part of the application. It consolidates the detailed notes in the other docs and links to them where useful.

> **Scope:** CampusShield AI is a local-first prototype. It produces *candidate* alerts from video for human review. It does not identify people, infer intent, or contact emergency services. Every AI output must be verified by an authorized person before any action is taken.

## Contents

1. [What the system does](#1-what-the-system-does)
2. [Components and technologies](#2-components-and-technologies)
3. [Project layout](#3-project-layout)
4. [Running the project](#4-running-the-project)
5. [Using the application](#5-using-the-application)
6. [Roles and permissions](#6-roles-and-permissions)
7. [Incident and assignment workflow](#7-incident-and-assignment-workflow)
8. [Configuration reference](#8-configuration-reference)
9. [API overview](#9-api-overview)
10. [Testing and builds](#10-testing-and-builds)
11. [Troubleshooting](#11-troubleshooting)
12. [Limits and responsible use](#12-limits-and-responsible-use)
13. [Related documents](#13-related-documents)

---

## 1. What the system does

| Capability | Description |
| --- | --- |
| Video analysis | Upload an MP4 or AVI. OpenCV samples frames and YOLO11n detects people and objects. |
| Live cameras | Connect an RTSP/RTSPS camera and view periodic snapshots in the browser. |
| Candidate alerts | Crowd-threshold and restricted-zone rules, plus experimental object/fire/smoke labels, create incident candidates. |
| Human review | Officers verify, reject, or re-rate each candidate and add notes. |
| Responder workflow | Verified incidents are assigned to a responder, who acknowledges, responds, and resolves them. |
| Audit and notifications | Incident history, per-user notifications, and real-time WebSocket updates. |
| Analytics and reports | Dashboard counts from the database and CSV export of incident rows. |

## 2. Components and technologies

### Backend (`backend/`)

| Component | Version | Purpose |
| --- | --- | --- |
| Python | 3.11 or 3.12 | Runtime |
| FastAPI | 0.115.12 | REST API, WebSockets, background tasks, Swagger UI |
| Uvicorn | 0.34.0 (standard) | ASGI server |
| SQLAlchemy | 2.0.39 | ORM and database access |
| Alembic | 1.15.1 | Schema migrations (`backend/alembic/`) |
| pydantic-settings | 2.8.1 | Loads configuration from `.env` and environment variables |
| python-jose | 3.4.0 | JWT creation and validation |
| pwdlib[argon2] | 0.2.1 | Argon2 password hashing |
| python-multipart | 0.0.20 | File upload parsing |
| email-validator | 2.2.0 | Email validation in request schemas |
| OpenCV (headless) | 4.11.0.86 | Video decoding and frame sampling |
| Ultralytics | 8.3.94 | YOLO11n model loading and inference (AGPL-3.0) |
| psycopg (binary) | 3.2.6 | PostgreSQL driver (optional) |
| pytest / httpx | 8.3.5 / 0.28.1 | Automated tests |

Key backend modules in `backend/app/`:

| Module | Responsibility |
| --- | --- |
| `main.py` | App creation, CORS, trusted hosts, security headers, rate limiting, startup/shutdown |
| `api.py` | All REST routes |
| `auth.py` | Password hashing, JWT issue/verify, role checks |
| `models.py` / `schemas.py` | Database tables and request/response shapes |
| `database.py` | SQLAlchemy engine and sessions |
| `config.py` | Settings (see [section 8](#8-configuration-reference)) |
| `video.py` | Background video job: decode, detect, apply rules, create candidates |
| `live_camera.py` | RTSP live-stream manager (max two concurrent streams) |
| `camera_security.py` | RTSP/RTSPS URL validation |
| `websocket.py` | Per-user authenticated WebSocket hub |
| `middleware.py` | In-memory request rate limiter |
| `bootstrap_admin.py` | Creates the first administrator from `.env` values |

### AI engine (`ai_engine/`)

| Model | Use | License / note |
| --- | --- | --- |
| YOLO11n (`yolo11n.pt`) | COCO `person`, `knife`, `baseball bat`; crowd and zone rules | Ultralytics AGPL-3.0 |
| Fire/smoke YOLOv8n | `fire`, `smoke` candidates (experimental) | AGPL-3.0; D-Fire fine-tune |
| Weapon-object YOLOv8n | `Gun`, `explosion`, `grenade`, `knife` candidates (experimental) | Model card says MIT; dataset license unclear |

Weights are downloaded by a script (see [section 4](#4-running-the-project)) and are not committed. Details are in [ai_models.md](./ai_models.md).

### Frontend (`frontend/`)

| Component | Version | Purpose |
| --- | --- | --- |
| React | 19.0.0 | UI |
| React DOM | 19.0.0 | Browser rendering |
| Vite | 6.4.6 | Dev server and production build |
| @vitejs/plugin-react | 4.3.4 | React support in Vite |
| Recharts | 2.15.1 | Analytics charts |
| lucide-react | 0.468.0 | Icons |

The UI is a single-page dashboard. `frontend/src/App.jsx` contains the main application and pages, `reports.js` builds CSV exports, and the stylesheets are `styles.css`, `admin.css`, `live.css`, `operations.css`, and `settings.css`. The API base URL comes from `VITE_API_URL` and defaults to `http://127.0.0.1:8000`.

### Storage and infrastructure

| Item | Details |
| --- | --- |
| Database | SQLite by default (`campusshield.db`); PostgreSQL via `DATABASE_URL` |
| Uploads | `storage/uploads/` (UUID file names, not served by the static frontend) |
| Evidence frames | `storage/evidence/` (annotated JPEGs, served only after role and assignment checks) |
| Sample videos | `storage/sample_videos/` |
| Scripts | `scripts/*.cmd` launchers and matching `*.ps1` / `*.py` implementations |

### How the parts connect

```mermaid
flowchart LR
    UI[React dashboard] -->|REST + JWT| API[FastAPI]
    UI -->|WebSocket| API
    API --> DB[(SQLite or PostgreSQL)]
    API --> Files[storage/uploads and storage/evidence]
    API --> Job[Background video job]
    Job --> CV[OpenCV frame sampling]
    CV --> YOLO[YOLO11n plus optional specialist models]
    YOLO --> Rules[Crowd and restricted-zone rules]
    Rules --> DB
    DB --> Review[Officer review]
    Review --> Assign[Responder assignment]
```

## 3. Project layout

```text
.
├── README.md                 Quick start and overview
├── .env.example              Configuration template (copy to .env)
├── backend/
│   ├── requirements.txt      Python dependencies
│   ├── alembic.ini           Migration config
│   ├── alembic/              Migration environment and versions
│   ├── app/                  Application code (see section 2)
│   └── tests/                Backend test suite
├── frontend/
│   ├── package.json          npm dependencies and scripts
│   ├── vite.config.js        Vite configuration
│   ├── index.html
│   └── src/                  React source
├── ai_engine/
│   ├── models/               Downloaded weights (ignored by Git)
│   ├── detection/            Specialist detector logic
│   ├── datasets/             Local training data (ignored by Git)
│   └── training/             Dataset YAML examples
├── scripts/                  Setup, run, test, model, and training helpers
├── storage/                  Uploads, evidence, and sample videos
└── docs/                     Detailed documentation
```

## 4. Running the project

### 4.1 Prerequisites

- Windows with PowerShell.
- Python 3.11 or 3.12 (from python.org or Windows Package Manager).
- Node.js LTS with npm.
- About 2 GB of free disk space for CPU PyTorch and video storage.
- PostgreSQL only if you want it. SQLite needs no separate server.

### 4.2 First-time setup

From the project root, in PowerShell:

```powershell
# 1. Create your local configuration
Copy-Item .env.example .env
```

2. Open `.env` and set `JWT_SECRET` to a private random value:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep `.env` out of source control. If `JWT_SECRET` is blank, a random secret is generated on each start, so sessions expire on restart.

```powershell
# 3. Create the Python venv (backend\.venv) and install frontend packages
.\scripts\setup.cmd

# 4. Download and verify the YOLO11n base model and the specialist weights
.\scripts\download-model.cmd
```

`setup.cmd` runs `pip install -r backend\requirements.txt` and `npm install` in `frontend/`. The `.cmd` launchers avoid changing PowerShell's execution policy.

### 4.3 Create the first administrator

Public registration only creates `VIEWER` accounts, so the first administrator must be created from configuration. Add these lines to `.env`, using a unique password of at least 16 characters:

```powershell
BOOTSTRAP_ADMIN_EMAIL=admin@your-campus.edu
BOOTSTRAP_ADMIN_NAME=Campus Administrator
BOOTSTRAP_ADMIN_PASSWORD=<your unique 16+ character password>
```

Then run:

```powershell
.\scripts\bootstrap-admin.cmd
```

There are no default credentials. Remove the password from `.env` once the account exists, if you do not need it again.

### 4.4 Start the application

Use two terminals from the project root.

Terminal 1, backend:

```powershell
.\scripts\start-backend.cmd
```

This applies Alembic migrations, then starts FastAPI with auto-reload at `http://127.0.0.1:8000`.

Terminal 2, frontend:

```powershell
.\scripts\start-frontend.cmd
```

This starts Vite at `http://127.0.0.1:5173`.

| URL | What it is |
| --- | --- |
| <http://127.0.0.1:5173> | Dashboard |
| <http://127.0.0.1:8000/docs> | Swagger UI (interactive API docs) |
| <http://127.0.0.1:8000/health> | Health check (`{"status": "ok"}`) |

The server binds to loopback only. To reach it from other machines, you would need to change the launcher and review the security notes in [setup_guide.md](./setup_guide.md) first.

### 4.5 Run with PostgreSQL (optional)

1. Install and start PostgreSQL separately.
2. In `.env`, set `DATABASE_URL` using the `postgresql+psycopg` dialect:

   ```powershell
   DATABASE_URL=postgresql+psycopg://campusshield:password@localhost:5432/campusshield
   ```

3. Start the backend as usual. Migrations run at startup. To run them manually:

   ```powershell
   backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head
   ```

Do not commit database credentials.

### 4.6 Connect a live camera (optional)

- The camera or phone must expose an `rtsp://` or `rtsps://` URL, for example through an IP-camera app.
- The API host and the camera must be on the same reachable network.
- The URL is stored as entered and is not returned by the camera list API. It is not encrypted, so keep the database restricted.
- Up to two live streams can run at once.

## 5. Using the application

Sign in with an administrator account, or with an account that an administrator has created. The sidebar shows only the pages your role allows.

### 5.1 Page reference

| Sidebar label | Who can use it | What to do there |
| --- | --- | --- |
| **Overview** | Admins, officers, viewers | Dashboard counts and recent incidents |
| **My assignments** | Responders | See assigned incidents, then acknowledge, decline, respond, add notes, or resolve |
| **Alert review** | Admins and officers | Verify or reject candidates, change severity with a reason, add notes, view evidence and history |
| **Video analysis** | Admins and officers | Upload an MP4/AVI, start analysis, and check job progress |
| **Live cameras** | Admins and officers | Start or stop a camera feed and view snapshots |
| **Camera registry** | Admins | Add, edit, or delete cameras |
| **Restricted zones** | Admins | Draw or enter normalized rectangles (0 to 1) for each camera |
| **Detection settings** | Admins | Change confidence, crowd threshold, and frame interval (saved in the database) |
| **Responders** | Admins and officers | See responder roster and workload; assign verified incidents |
| **Reports** | Admins, officers, viewers | Review analytics and export incident rows to CSV |
| **People** | Admins | Create officer and responder accounts; activate or deactivate users |

Notifications are private to each user and appear in the notification history. Incident changes also arrive in real time over WebSockets.

### 5.2 Analyze a recorded video

1. Open **Video analysis** and choose an authorized MP4 or AVI file. Files are limited by `MAX_UPLOAD_MB` (default 300) and checked for extension.
2. Start analysis. It runs as a background job.
3. Watch the job status and progress. Frames are sampled every `FRAME_INTERVAL` frames (default 12).
4. When the job finishes, open **Alert review**. Each category (crowd, restricted entry, possible weapon-like object, fire/smoke, fall) creates at most one candidate per video job, with a timestamp and an annotated evidence frame.

To try the system, use the sample clips in `storage/sample_videos/`. `opencv_pedestrians.avi` and its MP4 copy contain real pedestrians and usually produce person detections. The `synthetic_*` clips are drawings for format testing and may produce no detections. To regenerate them:

```powershell
backend\.venv\Scripts\python.exe scripts\generate-sample-videos.py
```

### 5.3 Review candidates

1. In **Alert review**, open a candidate.
2. Check the evidence frame and the timeline in the history.
3. Click **Verify** (with an optional note) or **Reject** (with a required reason).
4. To change severity (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), give a reason. Severity is a review priority, not a validated emergency rating.
5. Add notes as needed. Every change is recorded in the incident history.

### 5.4 Assign and resolve

1. Create a responder account in **People**.
2. On the **Responders** page, assign a **verified** incident to an active responder. Assignment is only allowed after verification.
3. The responder signs in and uses **My assignments** to acknowledge, mark as responding, add notes, or resolve. A responder can decline, which returns the incident for reassignment.
4. Officers and admins can close verified or resolved incidents.

### 5.5 Configure cameras and zones

1. In **Camera registry**, add a camera with a name and location, and optionally an RTSP/RTSPS URL.
2. In **Restricted zones**, select the camera and enter a rectangle using normalized coordinates between 0 and 1 (top-left and bottom-right). Check the coordinates against authorized camera imagery before relying on them.
3. Restricted entry fires when the center of a detected person falls inside a zone.

### 5.6 Tune detection

In **Detection settings**, administrators can change:

| Setting | Default | Effect |
| --- | --- | --- |
| Detection confidence | `0.35` | Minimum YOLO confidence (clamped to 0.05 to 0.99) |
| Crowd threshold | `8` | Number of people in one sampled frame needed for a crowd candidate (2 to 500) |
| Frame interval | `12` | Process every Nth frame (1 to 300) |

Saved values override `.env` defaults for new analysis jobs.

## 6. Roles and permissions

| Role | How it is assigned | Main abilities |
| --- | --- | --- |
| `VIEWER` | Self-registration (default) | Signed-in access with minimal permissions |
| `OFFICER` | Created by an admin | Upload and analyze video, start live cameras, review, verify, reject, change severity, assign, close incidents |
| `RESPONDER` | Created by an admin | See only assigned incidents and their evidence; update assignment status; add notes |
| `ADMIN` | Bootstrap script or another admin | Everything above, plus user management, camera registry, zones, and detection settings |

Permission checks run on the server for every route. The UI only hides what the server would reject anyway.

## 7. Incident and assignment workflow

Incident status (`status`):

```text
PENDING_REVIEW ──verify──► VERIFIED ──assign──► ASSIGNED ──► ACKNOWLEDGED ──► RESPONDING ──► RESOLVED
      │                       │                     │                                           │
      └──reject──► REJECTED   └──close──► CLOSED    └──decline (returns for reassignment)       └──close──► CLOSED
```

- New candidates start as `PENDING_REVIEW`.
- Only `ADMIN` and `OFFICER` can verify, reject, change severity, or assign.
- Assignment requires `VERIFIED`. Invalid status jumps are rejected by the server.
- Assignment status moves through `ASSIGNED → ACKNOWLEDGED → RESPONDING → RESOLVED`, or `ASSIGNED → DECLINED`.

Severity values: `LOW`, `MEDIUM` (default), `HIGH`, `CRITICAL`.

## 8. Configuration reference

Set these in `.env` (copied from `.env.example`). Environment variables with the same names also work.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./campusshield.db` | SQLAlchemy URL for SQLite or PostgreSQL |
| `JWT_SECRET` | Random per process if blank | Token signing key. Set a stable private value. |
| `FRONTEND_ORIGIN` | `http://127.0.0.1:5173` | Allowed browser origin for CORS |
| `MAX_UPLOAD_MB` | `300` | Maximum upload size |
| `DETECTION_CONFIDENCE` | `0.35` | Default YOLO confidence |
| `CROWD_THRESHOLD` | `8` | Default crowd count |
| `FRAME_INTERVAL` | `12` | Default frame sampling interval |
| `BOOTSTRAP_ADMIN_EMAIL` / `_NAME` / `_PASSWORD` | blank | Used once by `bootstrap-admin` |

Other settings in `backend/app/config.py` (not in `.env.example`): `ACCESS_TOKEN_MINUTES` (45), `UPLOAD_DIR` (`storage/uploads`), `EVIDENCE_DIR` (`storage/evidence`), `YOLO_MODEL_PATH` (`ai_engine/models/yolo11n.pt`).

## 9. API overview

Interactive docs are at <http://127.0.0.1:8000/docs>. Routes are grouped as follows:

| Prefix | Purpose |
| --- | --- |
| `/api/auth` | Register, log in, current profile, log out |
| `/api/users` | Admin user creation and activation |
| `/api/cameras` | Camera registry, live start/stop/status/frame, restricted zones |
| `/api/videos` | Upload, analyze, job status, detections |
| `/api/incidents` | List, create, detail, history, evidence, verify, reject, severity, status, notes |
| `/api/responders`, `/api/assignments` | Responder roster, assignment, assignment status |
| `/api/settings/detection` | Read and update detection settings (admin) |
| `/api/notifications` | Notification history and read state |
| `/api/analytics` | Dashboard, incidents, severity, locations, response times |
| `/api/ws/notifications`, `/api/ws/incidents` | Authenticated WebSocket channels |
| `/health` | Health check (no auth) |

Authenticated requests send `Authorization: Bearer <token>`. Full details are in [api_documentation.md](./api_documentation.md).

## 10. Testing and builds

| Task | Command |
| --- | --- |
| Backend tests | `.\scripts\test.cmd` |
| Frontend production build | `npm.cmd --prefix frontend run build` (output in `frontend/dist/`) |
| Check the model loads on CPU | `backend\.venv\Scripts\python.exe scripts\download-model.py` |
| Evaluate a trained detector | See the commands in [ai_models.md](./ai_models.md) (`scripts\evaluate_detector.py`) |

The backend tests use an isolated in-memory SQLite database. They cover registration role limits, authentication, role permissions, verification, assignment, status transitions, security headers, camera URL validation, and video processing. One test runs real YOLO inference when the weights are present.

## 11. Troubleshooting

| Symptom | Likely cause and fix |
| --- | --- |
| `Backend environment missing` | Run `.\scripts\setup.cmd` first. |
| `Node.js LTS is required` or `npm was not found` | Install Node.js LTS, then reopen the terminal. |
| `YOLO model not found` during analysis | Run `.\scripts\download-model.cmd`. |
| Sessions expire on every restart | Set a stable `JWT_SECRET` in `.env`. |
| Browser shows CORS or network errors | Confirm the backend is on `127.0.0.1:8000` and the dashboard is on `127.0.0.1:5173`, or update `FRONTEND_ORIGIN`. |
| `OpenCV could not decode this video` | The file is not a valid or readable MP4 or AVI. Try another file. |
| Upload rejected | Check the extension (MP4/AVI) and the size limit (`MAX_UPLOAD_MB`). |
| Cannot sign in as admin | Run `.\scripts\bootstrap-admin.cmd` after setting the `BOOTSTRAP_ADMIN_*` values. |
| Live camera will not start | Confirm the URL is `rtsp://` or `rtsps://`, the camera is reachable from the API host, and fewer than two streams are running. |
| Migration errors | Run the Alembic upgrade command from section 4.5 and read the error. |
| No detections on a sample video | `synthetic_*` clips are drawings and may not produce detections. Use `opencv_pedestrians`. |

## 12. Limits and responsible use

- **Model accuracy is unverified on campus footage.** The base YOLO11n model is a COCO detector. The specialist models are experimental and have not been independently evaluated. Expect misses and false positives.
- **Not implemented:** fighting or action recognition, validated fall detection (the posture cue is experimental), USB webcam capture, face or identity recognition.
- **Prototype operations only:** SQLite, in-memory rate limiting, and a single-process live-camera monitor. Production needs PostgreSQL, shared rate limiting, managed workers, TLS, a secrets manager, object storage, retention policies, and monitoring.
- **Licenses:** Ultralytics and the fire/smoke model are AGPL-3.0. The weapon model's training-data license is unclear. Review licenses before redistribution or commercial use.
- **Privacy:** use only footage you are authorized to process, and minimize identifiable information.
- **Human decision-making:** do not use this system as a sole safety control, or to accuse, identify, or make decisions about individuals.

## 13. Related documents

- [setup_guide.md](./setup_guide.md): setup details and deployment notes
- [architecture.md](./architecture.md): trust boundaries and component diagram
- [api_documentation.md](./api_documentation.md): endpoint reference
- [database_schema.md](./database_schema.md): tables and relationships
- [ai_models.md](./ai_models.md): models, labels, licenses, and training and evaluation
