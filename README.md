# CampusShield AI

CampusShield AI is a local-first campus safety operations prototype. It connects authorized video uploads to real YOLO person detection, creates candidate alerts, and gives security staff a human review and responder workflow. It does not identify people, infer criminal intent, or contact emergency services.

## What Works

- FastAPI backend with JWT authentication, Argon2 password hashing, role checks, audit history, per-user notifications, and WebSockets.
- React dashboard with role-scoped navigation, incident review, evidence details, camera and user administration, restricted-zone setup, persisted detection settings, responder coordination, analytics, and video job status.
- MP4/AVI upload with size and extension checks; OpenCV frame sampling; YOLO11n plus optional fire/smoke and weapon-object candidate detectors on CPU or CUDA when available.
- Rule-based crowd threshold and normalized restricted-zone events. An explicitly experimental horizontal-person posture cue can emit a low-confidence fall candidate.
- SQLite for local development and PostgreSQL via `DATABASE_URL`; an Alembic initial schema migration is included.

## Important Limits

The base YOLO11n model is a COCO detector. The optional fire/smoke model is a D-Fire fine-tune; the optional weapon model is a third-party experimental detector. COCO knife/baseball-bat labels and specialist gun/knife/explosion labels create only possible-object candidates. These models have not been independently evaluated on campus CCTV and can miss events or produce false positives. Fighting and validated fall/action recognition are not implemented; the existing posture cue is experimental. Do not use this prototype as a sole safety control or to accuse, identify, or make decisions about individuals. Every AI output requires authorized human review.

Ultralytics and the fire/smoke model are AGPL-3.0. The weapon model card declares MIT but does not establish a clear license for its custom training dataset. Review current package, weight, and dataset licenses before redistribution or commercial use.

## Architecture

```mermaid
flowchart LR
    Browser[React operations dashboard] -->|JWT REST / WebSocket| API[FastAPI]
    API --> DB[(SQLite local / PostgreSQL configured)]
    API --> Store[Private upload and evidence folders]
    API --> Jobs[Background video job]
    Jobs --> CV[OpenCV frame sampler]
    CV --> YOLO[YOLO11n person/object inference]
    YOLO --> Rules[Crowd and restricted-zone rules]
    Rules --> Candidate[Candidate incident]
    Candidate --> DB
    Candidate --> Review[Officer verifies or rejects]
    Review --> Assign[Responder assignment and status]
    Assign --> API
```

## Requirements

Windows, Python 3.11 or 3.12, Node.js LTS/npm, and about 2 GB of free space for CPU PyTorch plus video storage. PostgreSQL is optional for local demonstration; SQLite is the default.

## Setup

Copy the environment template in PowerShell:

```powershell
Copy-Item .env.example .env
```

Set `JWT_SECRET` in `.env` to a private random value (generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`). Keep `.env` out of source control. The local app binds to loopback only. If left blank, a random development secret is generated per process and sessions will expire on restart.

From the project root, run these command launchers. They do not require changing PowerShell's execution policy:

```powershell
.\scripts\setup.cmd
.\scripts\download-model.cmd
.\scripts\start-backend.cmd
```

In a second terminal:

```powershell
.\scripts\start-frontend.cmd
```

Open <http://127.0.0.1:5173>. Swagger/OpenAPI is at <http://127.0.0.1:8000/docs>; health is at <http://127.0.0.1:8000/health>.

For live RTSP cameras, the server and camera/phone must be able to reach each other on the LAN, and the camera or phone app must provide an `rtsp://` or `rtsps://` URL. Add that URL under **Camera registry**, then start its feed from **Live cameras**. For this local-only prototype the URL is stored as supplied, not encrypted; it is not returned by the camera list API. Live mode is limited to two concurrent streams.

Create the first administrator by setting these values in the ignored workspace `.env` file. Choose a unique password of at least 16 characters; do not reuse any password shared in chat:

```powershell
BOOTSTRAP_ADMIN_EMAIL=admin@your-campus.edu
BOOTSTRAP_ADMIN_NAME=Campus Administrator
BOOTSTRAP_ADMIN_PASSWORD=<your unique 16+ character password>
```

Then run the bootstrap command:

```powershell
.\scripts\bootstrap-admin.cmd
```

Public registration creates viewer accounts only. Administrators can provision officers and responders from **People**. No default credentials are included.

## Demonstration

1. Sign in with the administrator account you provisioned.
2. For a live source, add an RTSP/RTSPS URL under **Camera registry**, and use **Live cameras** to connect/stop and view the feed. A phone needs an IP-camera app that exposes RTSP; phone and server must share a reachable network.
3. Configure a restricted rectangle under **Restricted zones**. Coordinates are normalized between 0 and 1 and must be checked against authorized camera imagery.
4. Sample clips are in `storage/sample_videos`: `opencv_pedestrians.avi` and its MP4 transcode contain OpenCV's pedestrian sample (Apache-2.0 repository; source [vtest.avi](https://github.com/opencv/opencv/blob/4.x/samples/data/vtest.avi)); `synthetic_*` clips are labeled drawings for format testing and may not produce detections. Upload a clip through **Video analysis**. Regenerate the synthetic clips and transcode the pedestrian AVI with `backend\.venv\Scripts\python.exe scripts\generate-sample-videos.py`.
5. Upload an authorized MP4/AVI recording under **Video analysis**. YOLO11n detects people, knives, and bats; specialist weights add experimental fire/smoke and weapon-object candidates. Crowd and restricted-zone rules also run when configured. Every result needs human review.
6. Review the job status. Frames are sampled every `FRAME_INTERVAL` frames and inference uses CPU unless CUDA is available.
7. Inspect candidate alerts in **Alert review**. Verify or reject each candidate; change severity only with a reason.
8. Add a responder account under **People**, verify a candidate, and assign it from **Responders**. The responder can acknowledge, decline, respond, add notes, and resolve the incident.
9. Check dashboard analytics and notification history. Counts are database-backed, not seeded sample data. Reports can export incident rows to CSV.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./campusshield.db` | SQLAlchemy URL; PostgreSQL example is in `.env.example` |
| `JWT_SECRET` | Random per process if unset | Set a stable private value for persistent sessions |
| `FRONTEND_ORIGIN` | `http://127.0.0.1:5173` | Allowed browser origin |
| `MAX_UPLOAD_MB` | `300` | Maximum video upload size |
| `DETECTION_CONFIDENCE` | `0.35` | YOLO confidence threshold |
| `CROWD_THRESHOLD` | `8` | Detected people needed for a crowd candidate |
| `FRAME_INTERVAL` | `12` | Process every Nth frame |

For PostgreSQL, provision the server separately and set `DATABASE_URL` in `.env`, for example `postgresql+psycopg://campusshield:...@localhost:5432/campusshield`. Migrations run at backend startup; manual command: `backend\.venv\Scripts\python.exe -m alembic -c backend/alembic.ini upgrade head`. Do not put database credentials in source control.

## Tests

```powershell
.\scripts\test.cmd
```

The backend tests use isolated in-memory SQLite and cover registration role restrictions, authentication, role permissions, incident verification, responder assignment, status transitions, and security headers. A model-enabled integration test decodes a generated AVI and runs actual YOLO inference when the weights are present. Frontend production build: `npm.cmd --prefix frontend run build`.

## Model Training

No labeled campus data is included. Prepare authorized YOLO-labeled data with disjoint train/validation/test splits, then use `scripts/train_detector.py` to fine-tune and `scripts/evaluate_detector.py` to report held-out metrics. See [training and evaluation guidance](docs/ai_models.md); never claim accuracy without that test-set evaluation.

## API Groups

- `/api/auth`: register, login, current profile, logout.
- `/api/users`: administrator user provisioning and activation.
- `/api/cameras`: camera registry and restricted zones.
- `/api/videos`: secure upload, asynchronous analysis, status, detections.
- `/api/incidents`: candidate creation/list/detail, evidence, review, severity, notes, history, status.
- `/api/responders` and `/api/assignments`: responder roster and assignment workflow.
- `/api/notifications`: private notification history and read state.
- `/api/analytics`: dashboard, incident, category, location, and response-time summaries.
- `/api/ws/notifications` and `/api/ws/incidents`: authenticated WebSocket channels.

See [project documentation](docs/project_documentation.md) for components, usage, and run instructions. Also see [API documentation](docs/api_documentation.md), [AI model notes](docs/ai_models.md), [database schema](docs/database_schema.md), and [setup guide](docs/setup_guide.md).
