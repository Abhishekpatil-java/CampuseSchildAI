# Database Schema

All rows use SQLAlchemy models and are versioned through Alembic. SQLite is the local default; set `DATABASE_URL` to PostgreSQL for a server deployment. Timestamps are UTC. Evidence and video bytes stay in controlled filesystem storage, not database blobs.

| Table | Purpose | Important relations |
| --- | --- | --- |
| `users` | Account, role, activation, password hash | Referenced by audits, reviews, notes, assignments, notifications |
| `cameras` | Source metadata and campus location | Referenced by incidents, jobs, restricted zones |
| `incidents` | Candidate/verified event, severity, model metadata, evidence path | Optional camera; video id; reviewer |
| `assignments` | Responder ownership and response status | Incident and responder user |
| `incident_history` | Append-only review, status, and note events | Incident and optional actor |
| `notifications` | Per-user inbox and read state | User and optional incident |
| `video_analysis_jobs` | Upload metadata, progress, result state | Optional camera |
| `restricted_zones` | Normalized camera rectangle and name | Camera |
| `model_configurations` | Persisted confidence, crowd, and sampling settings | Optional updating user |
| `audit_logs` | Administrative and workflow actions | Optional actor |

Indexes cover user email, incident category/severity/status/time, assignment incident/responder, history incident, notification user, camera-zone relation, video job status, and audit action. The database intentionally does not store faces, identities derived from footage, or direct emergency-service contact details.
