import os
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError, jwt
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, require_roles, verify_password
from app.camera_security import validate_rtsp_uri
from app.config import settings
from app.database import get_db
from app.models import Assignment, AuditLog, Camera, Incident, IncidentEvent, ModelConfiguration, Notification, RestrictedZone, User, VideoJob
from app.schemas import AssignmentCreate, AssignmentUpdate, CameraCreate, DetectionSettings, IncidentCreate, NoteCreate, RejectRequest, RegisterRequest, SeverityRequest, StatusRequest, UserCreate, UserView, VerifyRequest, ZoneCreate
from app.live_camera import live_cameras
from app.video import job_payload, process_video
from app.websocket import hub

router = APIRouter(prefix="/api")
STAFF = ("ADMIN", "OFFICER")
REVIEWERS = ("ADMIN", "OFFICER")


def audit(db: Session, actor: User, action: str, resource: str, detail: str = ""):
    db.add(AuditLog(actor_id=actor.id, action=action, resource=resource, detail=detail[:2000]))


def add_history(db: Session, incident: Incident, actor: User | None, event: str, detail: str = ""):
    db.add(IncidentEvent(incident_id=incident.id, actor_id=actor.id if actor else None, event=event, detail=detail[:2000]))


def incident_view(incident: Incident, db: Session) -> dict:
    assignments = db.scalars(select(Assignment).where(Assignment.incident_id == incident.id)).all()
    return {
        "id": incident.id, "category": incident.category, "severity": incident.severity,
        "status": incident.status, "confidence": incident.confidence, "description": incident.description,
        "location": incident.location, "camera_id": incident.camera_id, "camera_name": incident.camera.name if incident.camera else None,
        "video_id": incident.video_id, "video_timestamp": incident.video_timestamp,
        "model_name": incident.model_name, "created_at": incident.created_at,
        "has_evidence": bool(incident.evidence_path), "rejection_reason": incident.rejection_reason,
        "assignments": [{"id": item.id, "responder_id": item.responder_id, "responder_name": item.responder.name,
                         "status": item.status, "created_at": item.created_at, "note": item.note} for item in assignments],
    }


def visible_incident(incident_id: int, db: Session, user: User) -> Incident:
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(404, "Incident not found")
    if user.role == "RESPONDER":
        assigned = db.scalar(select(Assignment.id).where(Assignment.incident_id == incident_id, Assignment.responder_id == user.id))
        if not assigned:
            raise HTTPException(403, "This incident is not assigned to you")
    return incident


def create_notification(db: Session, user: User, incident: Incident, title: str, message: str):
    notification = Notification(user_id=user.id, incident_id=incident.id, title=title, message=message)
    db.add(notification)
    db.flush()
    return notification


@router.post("/auth/register", status_code=201)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.email == payload.email.lower())):
        raise HTTPException(409, "An account with this email already exists")
    user = User(email=payload.email.lower(), name=payload.name.strip(), password_hash=hash_password(payload.password), role="VIEWER")
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserView.model_validate(user)


@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if not user or not user.active or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect", headers={"WWW-Authenticate": "Bearer"})
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": UserView.model_validate(user).model_dump()}


@router.get("/auth/me", response_model=UserView)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/auth/logout")
def logout(user: User = Depends(get_current_user)):
    return {"message": "Session ended. Remove the access token from this device."}


@router.get("/users", response_model=list[UserView])
def list_users(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN"))):
    return db.scalars(select(User).order_by(User.name)).all()


@router.post("/users", response_model=UserView, status_code=201)
def create_user(payload: UserCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN"))):
    email = payload.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    user = User(email=email, name=payload.name.strip(), password_hash=hash_password(payload.password), role=payload.role)
    db.add(user)
    db.flush()
    audit(db, actor, "USER_CREATED", f"user:{user.id}", f"role={user.role}")
    db.commit()
    db.refresh(user)
    return user


@router.patch("/users/{user_id}/active")
def set_user_active(user_id: int, active: bool, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN"))):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    if user.id == actor.id and not active:
        raise HTTPException(400, "You cannot deactivate your own account")
    user.active = active
    audit(db, actor, "USER_STATUS_CHANGED", f"user:{user.id}", f"active={active}")
    db.commit()
    return {"id": user.id, "active": user.active}


@router.get("/cameras")
def list_cameras(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER", "RESPONDER"))):
    cameras = db.scalars(select(Camera).order_by(Camera.name)).all()
    result = []
    for camera in cameras:
        live = live_cameras.status(camera.id)
        result.append({"id": camera.id, "name": camera.name, "location": camera.location, "source_type": camera.source_type,
                       "active": camera.active, "status": live["status"] if live["status"] != "STOPPED" else ("READY" if camera.active else "OFFLINE"),
                       "live_status": live["status"]})
    return result


def camera_values(payload: CameraCreate) -> dict:
    values = payload.model_dump()
    source_uri = values["source_uri"]
    if payload.source_type == "RTSP":
        if not source_uri:
            raise HTTPException(422, "An RTSP/RTSPS URL is required for a live camera.")
        try:
            validate_rtsp_uri(source_uri)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    elif source_uri:
        raise HTTPException(422, "A source URL is only accepted for RTSP/RTSPS cameras.")
    return values


@router.post("/cameras", status_code=201)
def create_camera(payload: CameraCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN"))):
    camera = Camera(**camera_values(payload))
    db.add(camera)
    db.flush()
    audit(db, actor, "CAMERA_CREATED", f"camera:{camera.id}", camera.name)
    db.commit()
    db.refresh(camera)
    return {"id": camera.id, "name": camera.name, "location": camera.location, "source_type": camera.source_type, "active": camera.active}


@router.patch("/cameras/{camera_id}")
def update_camera(camera_id: int, payload: CameraCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN"))):
    camera = db.get(Camera, camera_id)
    if not camera:
        raise HTTPException(404, "Camera not found")
    values = camera_values(payload)
    if camera.source_type == "RTSP" and payload.source_type != "RTSP":
        live_cameras.stop(camera_id)
    for key, value in values.items():
        setattr(camera, key, value)
    audit(db, actor, "CAMERA_UPDATED", f"camera:{camera.id}", camera.name)
    db.commit()
    return {"id": camera.id, "name": camera.name, "location": camera.location, "source_type": camera.source_type, "active": camera.active}


@router.delete("/cameras/{camera_id}", status_code=204)
def delete_camera(camera_id: int, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN"))):
    camera = db.get(Camera, camera_id)
    if not camera:
        raise HTTPException(404, "Camera not found")
    live_cameras.stop(camera_id)
    camera.active = False
    audit(db, actor, "CAMERA_DEACTIVATED", f"camera:{camera.id}", camera.name)
    db.commit()


@router.post("/cameras/{camera_id}/live/start", status_code=202)
def start_live_camera(camera_id: int, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN", "OFFICER"))):
    camera = db.get(Camera, camera_id)
    if not camera or not camera.active:
        raise HTTPException(404, "Active camera not found")
    if camera.source_type != "RTSP" or not camera.source_uri:
        raise HTTPException(409, "This source is not configured as an RTSP/RTSPS stream.")
    try:
        validate_rtsp_uri(camera.source_uri)
        status = live_cameras.start(camera.id, camera.name, camera.location, camera.source_uri)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc
    audit(db, actor, "LIVE_CAMERA_STARTED", f"camera:{camera.id}", "RTSP connection requested")
    db.commit()
    return status


@router.post("/cameras/{camera_id}/live/stop")
def stop_live_camera(camera_id: int, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN", "OFFICER"))):
    camera = db.get(Camera, camera_id)
    if not camera:
        raise HTTPException(404, "Camera not found")
    status = live_cameras.stop(camera_id) or {"camera_id": camera_id, "status": "STOPPED"}
    audit(db, actor, "LIVE_CAMERA_STOPPED", f"camera:{camera_id}")
    db.commit()
    return status


@router.get("/cameras/{camera_id}/live/status")
def live_camera_status(camera_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER"))):
    if not db.get(Camera, camera_id):
        raise HTTPException(404, "Camera not found")
    return live_cameras.status(camera_id)


@router.get("/cameras/{camera_id}/live/frame")
def live_camera_frame(camera_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER"))):
    if not db.get(Camera, camera_id):
        raise HTTPException(404, "Camera not found")
    frame = live_cameras.snapshot(camera_id)
    if not frame:
        raise HTTPException(503, "No live frame is available yet. Check the stream status.")
    return Response(content=frame, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/cameras/{camera_id}/zones")
def list_zones(camera_id: int, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER"))):
    if not db.get(Camera, camera_id):
        raise HTTPException(404, "Camera not found")
    return db.scalars(select(RestrictedZone).where(RestrictedZone.camera_id == camera_id)).all()


@router.post("/cameras/{camera_id}/zones", status_code=201)
def add_zone(camera_id: int, payload: ZoneCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN"))):
    if payload.x1 >= payload.x2 or payload.y1 >= payload.y2:
        raise HTTPException(422, "Zone coordinates must define a non-empty rectangle")
    if not db.get(Camera, camera_id):
        raise HTTPException(404, "Camera not found")
    zone = RestrictedZone(camera_id=camera_id, **payload.model_dump())
    db.add(zone)
    audit(db, actor, "RESTRICTED_ZONE_CREATED", f"camera:{camera_id}", payload.name)
    db.commit()
    db.refresh(zone)
    return zone


@router.post("/videos/upload", status_code=201)
async def upload_video(file: UploadFile = File(...), camera_id: int | None = None,
                       db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN", "OFFICER"))):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".mp4", ".avi"}:
        raise HTTPException(415, "Only MP4 and AVI video files are accepted")
    if camera_id is not None and not db.get(Camera, camera_id):
        raise HTTPException(404, "Camera not found")
    root = Path(__file__).resolve().parents[2]
    upload_dir = (root / settings.upload_dir).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    job_id = str(uuid.uuid4())
    destination = (upload_dir / f"{job_id}{suffix}").resolve()
    if upload_dir not in destination.parents:
        raise HTTPException(400, "Invalid upload path")
    size = 0
    try:
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > settings.max_upload_mb * 1024 * 1024:
                    raise HTTPException(413, f"Video exceeds the {settings.max_upload_mb} MB upload limit")
                output.write(chunk)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    if size == 0:
        destination.unlink(missing_ok=True)
        raise HTTPException(400, "The uploaded video is empty")
    job = VideoJob(id=job_id, filename=Path(file.filename or "upload").name[:255], stored_path=str(destination), camera_id=camera_id)
    db.add(job)
    audit(db, actor, "VIDEO_UPLOADED", f"video:{job_id}", f"bytes={size}")
    db.commit()
    return job_payload(job)


@router.post("/videos/{video_id}/analyze", status_code=202)
def analyze_video(video_id: str, background: BackgroundTasks, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN", "OFFICER"))):
    job = db.get(VideoJob, video_id)
    if not job:
        raise HTTPException(404, "Video job not found")
    if job.status in {"QUEUED", "PROCESSING"}:
        raise HTTPException(409, "This video is already being analyzed")
    job.status, job.progress, job.error = "QUEUED", 0, None
    audit(db, actor, "VIDEO_ANALYSIS_QUEUED", f"video:{video_id}")
    db.commit()
    background.add_task(process_video, video_id)
    return job_payload(job)


@router.get("/videos/{video_id}/status")
def video_status(video_id: str, db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER"))):
    job = db.get(VideoJob, video_id)
    if not job:
        raise HTTPException(404, "Video job not found")
    return job_payload(job)


@router.get("/videos/{video_id}/detections")
def video_detections(video_id: str, db: Session = Depends(get_db), user: User = Depends(require_roles("ADMIN", "OFFICER", "RESPONDER"))):
    job = db.get(VideoJob, video_id)
    if not job:
        raise HTTPException(404, "Video job not found")
    incidents = db.scalars(select(Incident).where(Incident.video_id == video_id).order_by(Incident.created_at.desc())).all()
    if user.role == "RESPONDER":
        ids = set(db.scalars(select(Assignment.incident_id).where(Assignment.responder_id == user.id)).all())
        incidents = [item for item in incidents if item.id in ids]
    return [incident_view(item, db) for item in incidents]


@router.get("/incidents")
def list_incidents(status: str | None = None, category: str | None = None, db: Session = Depends(get_db), user: User = Depends(require_roles("ADMIN", "OFFICER", "RESPONDER"))):
    query = select(Incident).order_by(Incident.created_at.desc())
    if status:
        query = query.where(Incident.status == status.upper())
    if category:
        query = query.where(Incident.category == category.upper())
    incidents = db.scalars(query.limit(250)).all()
    if user.role == "RESPONDER":
        assigned = set(db.scalars(select(Assignment.incident_id).where(Assignment.responder_id == user.id)).all())
        incidents = [item for item in incidents if item.id in assigned]
    return [incident_view(item, db) for item in incidents]


@router.post("/incidents", status_code=201)
def create_incident(payload: IncidentCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN", "OFFICER"))):
    incident = Incident(category=payload.category, severity=payload.severity, description=payload.description,
                        location=payload.location, confidence=1.0, model_name="security-officer report")
    db.add(incident)
    db.flush()
    add_history(db, incident, actor, "DETECTED", "Manually reported by authorized staff.")
    audit(db, actor, "INCIDENT_CREATED", f"incident:{incident.id}")
    db.commit()
    db.refresh(incident)
    return incident_view(incident, db)


@router.get("/incidents/{incident_id}")
def get_incident(incident_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("ADMIN", "OFFICER", "RESPONDER"))):
    return incident_view(visible_incident(incident_id, db, user), db)


@router.get("/incidents/{incident_id}/history")
def incident_history(incident_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("ADMIN", "OFFICER", "RESPONDER"))):
    visible_incident(incident_id, db, user)
    return db.scalars(select(IncidentEvent).where(IncidentEvent.incident_id == incident_id).order_by(IncidentEvent.created_at)).all()


@router.get("/incidents/{incident_id}/evidence")
def incident_evidence(incident_id: int, db: Session = Depends(get_db), user: User = Depends(require_roles("ADMIN", "OFFICER", "RESPONDER"))):
    incident = visible_incident(incident_id, db, user)
    if not incident.evidence_path:
        raise HTTPException(404, "No evidence frame is available")
    root = (Path(__file__).resolve().parents[2] / settings.evidence_dir).resolve()
    evidence = Path(incident.evidence_path).resolve()
    if root not in evidence.parents or not evidence.is_file():
        raise HTTPException(404, "Evidence file not found")
    return FileResponse(evidence, media_type="image/jpeg", filename=evidence.name)


@router.patch("/incidents/{incident_id}/verify")
def verify_incident(incident_id: int, payload: VerifyRequest, db: Session = Depends(get_db), actor: User = Depends(require_roles(*REVIEWERS))):
    incident = visible_incident(incident_id, db, actor)
    if incident.status != "PENDING_REVIEW":
        raise HTTPException(409, "Only pending alerts can be verified")
    incident.status, incident.verified_by = "VERIFIED", actor.id
    add_history(db, incident, actor, "VERIFIED", payload.note or "Verified by security staff.")
    for recipient in db.scalars(select(User).where(User.role == "ADMIN", User.active.is_(True))):
        create_notification(db, recipient, incident, "Candidate verified", f"Incident #{incident.id} was verified.")
    audit(db, actor, "INCIDENT_VERIFIED", f"incident:{incident.id}")
    db.commit()
    return incident_view(incident, db)


@router.patch("/incidents/{incident_id}/reject")
def reject_incident(incident_id: int, payload: RejectRequest, db: Session = Depends(get_db), actor: User = Depends(require_roles(*REVIEWERS))):
    incident = visible_incident(incident_id, db, actor)
    if incident.status != "PENDING_REVIEW":
        raise HTTPException(409, "Only pending alerts can be rejected")
    incident.status, incident.rejection_reason, incident.verified_by = "REJECTED", payload.reason, actor.id
    add_history(db, incident, actor, "REJECTED", payload.reason)
    audit(db, actor, "INCIDENT_REJECTED", f"incident:{incident.id}", payload.reason)
    db.commit()
    return incident_view(incident, db)


@router.patch("/incidents/{incident_id}/severity")
def change_severity(incident_id: int, payload: SeverityRequest, db: Session = Depends(get_db), actor: User = Depends(require_roles(*REVIEWERS))):
    incident = visible_incident(incident_id, db, actor)
    previous = incident.severity
    incident.severity = payload.severity
    add_history(db, incident, actor, "SEVERITY_CHANGED", f"{previous} -> {payload.severity}: {payload.reason}")
    audit(db, actor, "INCIDENT_SEVERITY_CHANGED", f"incident:{incident.id}", payload.reason)
    db.commit()
    return incident_view(incident, db)


@router.patch("/incidents/{incident_id}/status")
def change_incident_status(incident_id: int, payload: StatusRequest, db: Session = Depends(get_db), actor: User = Depends(require_roles(*REVIEWERS))):
    incident = visible_incident(incident_id, db, actor)
    valid = {"VERIFIED": {"CLOSED"}, "RESOLVED": {"CLOSED"}}
    if payload.status not in valid.get(incident.status, set()):
        raise HTTPException(409, f"Cannot move an incident from {incident.status} to {payload.status}")
    incident.status = payload.status
    add_history(db, incident, actor, payload.status, payload.note or "")
    audit(db, actor, "INCIDENT_STATUS_CHANGED", f"incident:{incident.id}", payload.status)
    db.commit()
    return incident_view(incident, db)


@router.post("/incidents/{incident_id}/notes", status_code=201)
def add_incident_note(incident_id: int, payload: NoteCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN", "OFFICER", "RESPONDER"))):
    incident = visible_incident(incident_id, db, actor)
    add_history(db, incident, actor, "NOTE_ADDED", payload.note)
    audit(db, actor, "INCIDENT_NOTE_ADDED", f"incident:{incident.id}")
    db.commit()
    return {"message": "Note added"}


@router.get("/responders")
def list_responders(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER"))):
    people = db.scalars(select(User).where(User.role == "RESPONDER", User.active.is_(True)).order_by(User.name)).all()
    result = []
    for person in people:
        count = db.scalar(select(func.count(Assignment.id)).where(Assignment.responder_id == person.id, Assignment.status.not_in(["RESOLVED", "DECLINED"]))) or 0
        result.append({"id": person.id, "name": person.name, "email": person.email, "active_assignments": count, "availability": "BUSY" if count else "AVAILABLE"})
    return result


@router.get("/settings/detection")
def get_detection_settings(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN"))):
    configured = {item.name: item.value for item in db.scalars(select(ModelConfiguration)).all()}
    return {"detection_confidence": float(configured.get("detection_confidence", settings.detection_confidence)),
            "crowd_threshold": int(configured.get("crowd_threshold", settings.crowd_threshold)),
            "frame_interval": int(configured.get("frame_interval", settings.frame_interval))}


@router.put("/settings/detection")
def update_detection_settings(payload: DetectionSettings, db: Session = Depends(get_db), actor: User = Depends(require_roles("ADMIN"))):
    for name, value in payload.model_dump().items():
        configured = db.get(ModelConfiguration, name)
        if configured:
            configured.value = str(value)
            configured.updated_by = actor.id
        else:
            db.add(ModelConfiguration(name=name, value=str(value), updated_by=actor.id))
    audit(db, actor, "DETECTION_SETTINGS_UPDATED", "model_configurations", str(payload.model_dump()))
    db.commit()
    return get_detection_settings(db, actor)


@router.get("/responders/assignments")
def my_assignments(db: Session = Depends(get_db), user: User = Depends(require_roles("RESPONDER"))):
    assignments = db.scalars(select(Assignment).where(Assignment.responder_id == user.id).order_by(Assignment.created_at.desc())).all()
    return [{"id": item.id, "status": item.status, "created_at": item.created_at, "note": item.note, "incident": incident_view(item.incident, db)} for item in assignments]


@router.post("/incidents/{incident_id}/assign", status_code=201)
async def assign_responder(incident_id: int, payload: AssignmentCreate, db: Session = Depends(get_db), actor: User = Depends(require_roles(*REVIEWERS))):
    incident = visible_incident(incident_id, db, actor)
    if incident.status != "VERIFIED":
        raise HTTPException(409, "Only verified incidents can be assigned")
    responder = db.get(User, payload.responder_id)
    if not responder or responder.role != "RESPONDER" or not responder.active:
        raise HTTPException(404, "Active responder not found")
    assignment = Assignment(incident_id=incident.id, responder_id=responder.id)
    incident.status = "ASSIGNED"
    db.add(assignment)
    add_history(db, incident, actor, "ASSIGNED", f"Assigned to {responder.name}.")
    notification = create_notification(db, responder, incident, "New response assignment", f"{incident.category.replace('_', ' ').title()} · {incident.location}")
    audit(db, actor, "RESPONDER_ASSIGNED", f"incident:{incident.id}", f"responder:{responder.id}")
    db.commit()
    await hub.send_user(responder.id, {"type": "notification", "id": notification.id, "title": notification.title, "message": notification.message})
    return {"id": assignment.id, "incident_id": incident.id, "responder_id": responder.id, "status": assignment.status}


@router.patch("/assignments/{assignment_id}/status")
async def update_assignment(assignment_id: int, payload: AssignmentUpdate, db: Session = Depends(get_db), actor: User = Depends(get_current_user)):
    assignment = db.get(Assignment, assignment_id)
    if not assignment:
        raise HTTPException(404, "Assignment not found")
    if actor.role == "RESPONDER" and assignment.responder_id != actor.id:
        raise HTTPException(403, "This assignment belongs to another responder")
    if actor.role not in {"ADMIN", "OFFICER", "RESPONDER"}:
        raise HTTPException(403, "Your role cannot update assignments")
    transitions = {"ASSIGNED": {"ACKNOWLEDGED", "DECLINED"}, "ACKNOWLEDGED": {"RESPONDING"}, "RESPONDING": {"RESOLVED"}}
    if payload.status not in transitions.get(assignment.status, set()):
        raise HTTPException(409, f"Cannot move an assignment from {assignment.status} to {payload.status}")
    assignment.status = payload.status
    assignment.note = payload.note
    incident = assignment.incident
    if payload.status == "ACKNOWLEDGED":
        incident.status = "ACKNOWLEDGED"
    elif payload.status == "RESPONDING":
        incident.status = "RESPONDING"
    elif payload.status == "RESOLVED":
        incident.status = "RESOLVED"
    elif payload.status == "DECLINED":
        incident.status = "VERIFIED"
    add_history(db, incident, actor, payload.status, payload.note or "")
    audit(db, actor, "ASSIGNMENT_STATUS_CHANGED", f"assignment:{assignment.id}", payload.status)
    recipients = db.scalars(select(User).where(User.role.in_(["ADMIN", "OFFICER"]), User.active.is_(True))).all()
    for recipient in recipients:
        create_notification(db, recipient, incident, f"Responder {payload.status.lower()}", f"{assignment.responder.name} · incident #{incident.id}")
    db.commit()
    for recipient in recipients:
        await hub.send_user(recipient.id, {"type": "incident_update", "incident_id": incident.id, "status": incident.status})
    return {"id": assignment.id, "status": assignment.status, "incident_status": incident.status}


@router.get("/notifications")
def list_notifications(unread_only: bool = False, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = select(Notification).where(Notification.user_id == user.id).order_by(Notification.created_at.desc()).limit(100)
    if unread_only:
        query = query.where(Notification.read.is_(False))
    return db.scalars(query).all()


@router.patch("/notifications/{notification_id}/read")
def read_notification(notification_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    notification = db.get(Notification, notification_id)
    if not notification or notification.user_id != user.id:
        raise HTTPException(404, "Notification not found")
    notification.read = True
    db.commit()
    return {"id": notification.id, "read": notification.read}


@router.get("/analytics/dashboard")
def dashboard(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER", "VIEWER"))):
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=6)
    total = db.scalar(select(func.count(Incident.id))) or 0
    pending = db.scalar(select(func.count(Incident.id)).where(Incident.status == "PENDING_REVIEW")) or 0
    critical = db.scalar(select(func.count(Incident.id)).where(Incident.severity == "CRITICAL", Incident.status.not_in(["REJECTED", "CLOSED"]))) or 0
    verified = db.scalar(select(func.count(Incident.id)).where(Incident.status.not_in(["PENDING_REVIEW", "REJECTED"]))) or 0
    resolved = db.scalar(select(func.count(Incident.id)).where(Incident.status.in_(["RESOLVED", "CLOSED"]))) or 0
    cameras = db.scalar(select(func.count(Camera.id))) or 0
    active_cameras = db.scalar(select(func.count(Camera.id)).where(Camera.active.is_(True))) or 0
    categories = db.execute(select(Incident.category, func.count()).group_by(Incident.category)).all()
    severities = db.execute(select(Incident.severity, func.count()).group_by(Incident.severity)).all()
    locations = db.execute(select(Incident.location, func.count()).group_by(Incident.location).order_by(func.count().desc()).limit(5)).all()
    daily = db.execute(select(func.date(Incident.created_at), func.count()).where(Incident.created_at >= since).group_by(func.date(Incident.created_at)).order_by(func.date(Incident.created_at))).all()
    return {"total_incidents": total, "pending_alerts": pending, "critical_incidents": critical,
            "verified_incidents": verified, "resolved_incidents": resolved, "total_cameras": cameras,
            "active_cameras": active_cameras, "categories": [{"name": name, "value": value} for name, value in categories],
            "severities": [{"name": name, "value": value} for name, value in severities],
            "locations": [{"name": name, "value": value} for name, value in locations],
            "daily": [{"date": str(day), "value": value} for day, value in daily]}


@router.get("/analytics/incidents")
def analytics_incidents(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER", "VIEWER"))):
    return dashboard(db, _)


@router.get("/analytics/severity")
def analytics_severity(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER", "VIEWER"))):
    return db.execute(select(Incident.severity, func.count()).group_by(Incident.severity)).all()


@router.get("/analytics/locations")
def analytics_locations(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER", "VIEWER"))):
    return db.execute(select(Incident.location, func.count()).group_by(Incident.location).order_by(func.count().desc())).all()


@router.get("/analytics/response-times")
def response_times(db: Session = Depends(get_db), _: User = Depends(require_roles("ADMIN", "OFFICER", "VIEWER"))):
    return {"average_minutes": None, "sample_size": 0, "message": "Response-time metrics appear after verified assignments are completed."}


@router.websocket("/ws/notifications")
async def notification_socket(websocket: WebSocket, token: str):
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        user_id = int(payload["sub"])
    except (JWTError, KeyError, TypeError, ValueError):
        await websocket.close(code=4401)
        return
    db = next(get_db())
    user = db.get(User, user_id)
    if not user or not user.active:
        db.close()
        await websocket.close(code=4401)
        return
    await hub.connect(user_id, websocket)
    db.close()
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(user_id, websocket)


@router.websocket("/ws/incidents")
async def incident_socket(websocket: WebSocket, token: str):
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
        user_id = int(payload["sub"])
    except (JWTError, KeyError, TypeError, ValueError):
        await websocket.close(code=4401)
        return
    db = next(get_db())
    user = db.get(User, user_id)
    if not user or not user.active:
        db.close()
        await websocket.close(code=4401)
        return
    if user.role not in {"ADMIN", "OFFICER", "RESPONDER"}:
        db.close()
        await websocket.close(code=4403)
        return
    await hub.connect(user_id, websocket)
    db.close()
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        hub.disconnect(user_id, websocket)
