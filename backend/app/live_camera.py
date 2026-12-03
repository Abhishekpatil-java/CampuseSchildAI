import logging
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import Camera, Incident, IncidentEvent, ModelConfiguration, Notification, RestrictedZone, User
from app.websocket import hub
from ai_engine.detection.specialized import detect_specialized_candidates, load_specialized_models

logger = logging.getLogger(__name__)


@dataclass
class LiveSession:
    camera_id: int
    name: str
    location: str
    stop_event: threading.Event = field(default_factory=threading.Event)
    lock: threading.Lock = field(default_factory=threading.Lock)
    status: str = "CONNECTING"
    error: str | None = None
    frame: bytes | None = None
    frame_number: int = 0
    sampled_frames: int = 0
    last_objects: list[dict] = field(default_factory=list)
    thread: threading.Thread | None = None

    def public_status(self) -> dict:
        with self.lock:
            return {
                "camera_id": self.camera_id,
                "name": self.name,
                "location": self.location,
                "status": self.status,
                "error": self.error,
                "frame_number": self.frame_number,
                "sampled_frames": self.sampled_frames,
                "last_objects": list(self.last_objects),
            }


class LiveCameraManager:
    def __init__(self, max_cameras: int = 2):
        self.max_cameras = max_cameras
        self._sessions: dict[int, LiveSession] = {}
        self._lock = threading.Lock()

    def start(self, camera_id: int, name: str, location: str, source_uri: str) -> dict:
        with self._lock:
            current = self._sessions.get(camera_id)
            if current and current.thread and current.thread.is_alive():
                return current.public_status()
            active = sum(1 for session in self._sessions.values() if session.thread and session.thread.is_alive())
            if active >= self.max_cameras:
                raise RuntimeError(f"This local server supports at most {self.max_cameras} simultaneous camera streams.")
            session = LiveSession(camera_id=camera_id, name=name, location=location)
            worker = threading.Thread(target=self._run, args=(session, source_uri), name=f"camera-{camera_id}", daemon=True)
            session.thread = worker
            self._sessions[camera_id] = session
            worker.start()
            return session.public_status()

    def stop(self, camera_id: int) -> dict | None:
        with self._lock:
            session = self._sessions.get(camera_id)
            if not session:
                return None
            session.stop_event.set()
            with session.lock:
                session.status = "STOPPING"
            worker = session.thread
        if worker:
            worker.join(timeout=3)
        return session.public_status()

    def status(self, camera_id: int) -> dict:
        with self._lock:
            session = self._sessions.get(camera_id)
        if not session:
            return {"camera_id": camera_id, "status": "STOPPED", "frame_number": 0, "sampled_frames": 0, "last_objects": []}
        return session.public_status()

    def snapshot(self, camera_id: int) -> bytes | None:
        with self._lock:
            session = self._sessions.get(camera_id)
        if not session:
            return None
        with session.lock:
            return session.frame

    def stop_all(self):
        with self._lock:
            sessions = list(self._sessions.values())
        for session in sessions:
            session.stop_event.set()
        for session in sessions:
            if session.thread:
                session.thread.join(timeout=3)

    def _run(self, session: LiveSession, source_uri: str):
        capture = None
        try:
            import cv2
            import torch
            from ultralytics import YOLO

            capture = cv2.VideoCapture(
                source_uri,
                cv2.CAP_FFMPEG,
                [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000],
            )
            if not capture.isOpened():
                raise ConnectionError("stream unavailable")

            model_dir = Path(__file__).resolve().parents[2] / "ai_engine" / "models"
            base_path = model_dir / settings.yolo_model_path.split("/")[-1]
            if not base_path.is_file():
                raise FileNotFoundError("base model unavailable")
            base_model = YOLO(str(base_path))
            specialized_models, warnings = load_specialized_models(model_dir, YOLO)
            for warning in warnings:
                logger.warning("Optional live detector unavailable for camera %s: %s", session.camera_id, warning)
            device = 0 if torch.cuda.is_available() else "cpu"

            with SessionLocal() as db:
                configured = {item.name: item.value for item in db.scalars(select(ModelConfiguration)).all()}
                confidence_threshold = min(0.99, max(0.05, float(configured.get("detection_confidence", settings.detection_confidence))))
                crowd_threshold = min(500, max(2, int(configured.get("crowd_threshold", settings.crowd_threshold))))
                frame_interval = min(300, max(1, int(configured.get("frame_interval", settings.frame_interval))))
                zones = list(db.scalars(select(RestrictedZone).where(RestrictedZone.camera_id == session.camera_id, RestrictedZone.active.is_(True))))

            with session.lock:
                session.status = "CONNECTED"
                session.error = None

            last_candidate: dict[str, float] = {}
            while not session.stop_event.is_set():
                ok, frame = capture.read()
                if not ok:
                    raise ConnectionError("stream ended or camera stopped sending frames")
                session.frame_number += 1
                if session.frame_number % frame_interval:
                    continue
                session.sampled_frames += 1
                height, width = frame.shape[:2]
                result = base_model.predict(frame, conf=confidence_threshold, imgsz=640, device=device, verbose=False)[0]
                people = []
                events: list[dict] = []
                for box in result.boxes:
                    class_id = int(box.cls[0])
                    label = str(base_model.names.get(class_id, class_id)).lower()
                    bounds = [float(value) for value in box.xyxy[0].tolist()]
                    confidence = float(box.conf[0])
                    if class_id == 0:
                        people.append((*bounds, confidence))
                    elif label in {"knife", "baseball bat"}:
                        events.append({"category": "POTENTIAL_WEAPON", "severity": "MEDIUM", "confidence": confidence,
                                       "description": f"COCO detector labeled an object {label!r}; visual classification and context require human review.",
                                       "model_name": "YOLO11n COCO object detector", "label": label, "bounds": bounds})

                if len(people) >= crowd_threshold:
                    events.append({"category": "CROWD", "severity": "MEDIUM", "confidence": min(0.99, len(people) / max(crowd_threshold * 1.5, 1)),
                                   "description": "Crowd threshold exceeded in a sampled live frame; this is a raw person-box count.",
                                   "model_name": "YOLO11n + campus crowd rule", "label": "crowd threshold", "bounds": None})
                for x1, y1, x2, y2, confidence in people:
                    center_x, center_y = ((x1 + x2) / 2 / width, (y1 + y2) / 2 / height)
                    for zone in zones:
                        if zone.x1 <= center_x <= zone.x2 and zone.y1 <= center_y <= zone.y2:
                            events.append({"category": "RESTRICTED_ENTRY", "severity": "HIGH", "confidence": confidence,
                                           "description": f"Person box center overlapped restricted zone {zone.name!r}; human review is required.",
                                           "model_name": "YOLO11n + campus zone rule", "label": zone.name, "bounds": [x1, y1, x2, y2]})
                            break
                    if x2 - x1 > (y2 - y1) * 1.35:
                        events.append({"category": "FALL", "severity": "LOW", "confidence": min(0.55, confidence * 0.6),
                                       "description": "Experimental single-frame horizontal-person cue; not a validated fall classifier.",
                                       "model_name": "Experimental YOLO11n posture heuristic", "label": "posture cue", "bounds": [x1, y1, x2, y2]})
                events.extend(detect_specialized_candidates(frame, specialized_models, confidence_threshold, device))

                annotated = result.plot()
                for event in events:
                    bounds = event.get("bounds")
                    if bounds:
                        x1, y1, x2, y2 = [int(value) for value in bounds]
                        cv2.rectangle(annotated, (x1, y1), (x2, y2), (25, 45, 220), 2)
                        cv2.putText(annotated, f"{event.get('label', event['category'])} {event['confidence']:.2f}",
                                    (x1, max(y1 - 8, 18)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (25, 45, 220), 2, cv2.LINE_AA)
                encoded, jpeg = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 78])
                if encoded:
                    with session.lock:
                        session.frame = jpeg.tobytes()
                        session.last_objects = [{"label": event.get("label", event["category"]), "category": event["category"],
                                                 "confidence": round(event["confidence"], 3)} for event in events]
                        session.status = "CONNECTED"

                for event in events:
                    now = time.monotonic()
                    if now - last_candidate.get(event["category"], 0) < 60:
                        continue
                    last_candidate[event["category"]] = now
                    self._create_candidate(session, event, annotated, session.frame_number / (capture.get(cv2.CAP_PROP_FPS) or 25.0))
        except Exception as exc:
            failure = "Unable to connect to the RTSP stream. Check the URL, camera power, network access, and supported codec." if isinstance(exc, ConnectionError) else "Live analysis stopped because a camera or AI model operation failed."
            with session.lock:
                session.status = "ERROR" if not session.stop_event.is_set() else "STOPPED"
                session.error = None if session.stop_event.is_set() else failure
            if not session.stop_event.is_set():
                logger.error("Live camera %s stopped (%s)", session.camera_id, type(exc).__name__)
        finally:
            if capture is not None:
                capture.release()
            if session.stop_event.is_set():
                with session.lock:
                    session.status = "STOPPED"
                    session.error = None

    def _create_candidate(self, session: LiveSession, event: dict, frame, timestamp: float):
        import cv2

        root = Path(__file__).resolve().parents[2]
        evidence_dir = (root / settings.evidence_dir).resolve()
        evidence_dir.mkdir(parents=True, exist_ok=True)
        evidence = evidence_dir / f"live-{session.camera_id}-{uuid.uuid4()}.jpg"
        cv2.imwrite(str(evidence), frame)
        db = SessionLocal()
        try:
            incident = Incident(category=event["category"], severity=event["severity"], confidence=event["confidence"],
                                description=event["description"], location=session.location, camera_id=session.camera_id,
                                video_timestamp=timestamp, evidence_path=str(evidence), model_name=event["model_name"])
            db.add(incident)
            db.flush()
            db.add(IncidentEvent(incident_id=incident.id, event="DETECTED", detail="Candidate generated by live camera analysis; human review required."))
            recipients = db.scalars(select(User).where(User.role.in_(["ADMIN", "OFFICER"]), User.active.is_(True))).all()
            for recipient in recipients:
                db.add(Notification(user_id=recipient.id, incident_id=incident.id,
                                    title=f"{event['category'].replace('_', ' ').title()} candidate",
                                    message=f"{session.location} · live camera · human review required"))
            db.commit()
            for recipient in recipients:
                hub.publish_user(recipient.id, {"type": "incident_candidate", "incident_id": incident.id,
                                                "category": event["category"], "severity": event["severity"]})
        except Exception:
            db.rollback()
            logger.exception("Could not save live candidate for camera %s", session.camera_id)
        finally:
            db.close()


live_cameras = LiveCameraManager(max_cameras=2)
