# Architecture

```mermaid
flowchart TB
    subgraph Client
        UI[React + Vite dashboard]
        Charts[Recharts analytics]
    end
    subgraph Services
        REST[FastAPI REST API]
        WS[Per-user authenticated WebSockets]
        Auth[JWT + Argon2 + RBAC]
        Jobs[FastAPI background video job]
    end
    subgraph Data
        DB[(SQLAlchemy: SQLite or PostgreSQL)]
        Files[Controlled local upload/evidence storage]
        Migrations[Alembic]
    end
    subgraph Vision
        OpenCV[OpenCV metadata + frame sampling]
        Model[Ultralytics YOLO11n COCO detector]
        Rules[Crowd / restricted-zone rules]
        Heuristic[Experimental posture cue]
    end
    UI --> REST
    UI --> WS
    REST --> Auth
    REST --> DB
    REST --> Files
    REST --> Jobs
    Jobs --> OpenCV --> Model --> Rules
    Model --> Heuristic
    Rules --> DB
    Rules --> Files
    Migrations --> DB
    DB --> Charts
```

## Request and trust boundaries

- Browsers call the API with short-lived bearer tokens. Self-registration always creates `VIEWER`; an administrator provisions staff roles.
- Incidents begin as `PENDING_REVIEW`. Reviewers can verify/reject; assignment requires verification. The incident and assignment state machines reject invalid transitions.
- Responder incident reads are limited to assigned records. Evidence is returned only after role and assignment checks and a resolved-path containment check.
- Uploads are UUID-named, limited to MP4/AVI and configured size, and stored outside the static frontend. Video analysis runs in a FastAPI background task.
- Model output and heuristics produce candidate alerts only. The system does not identify faces, names, or intent.

## Operational boundary

The included SQLite mode, in-memory rate limiter, and up-to-two-camera RTSP monitor are for one-process local demonstrations. Use PostgreSQL, shared rate limiting, managed job workers, TLS, a secrets manager, object storage, retention policies, and operational monitoring before production deployment. USB webcam capture and fighting/action recognition remain unsupported.
