import logging
import uuid
from pathlib import Path

from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import Camera, Incident, IncidentEvent, ModelConfiguration, Notification, RestrictedZone, User, VideoJob
from app.websocket import hub
from ai_engine.detection.specialized import detect_specialized_candidates, load_specialized_models

logger = logging.getLogger(__name__)


def _paths() -> tuple[Path, Path]:
    root = Path(__file__).resolve().parents[2]
    upload = (root / settings.upload_dir).resolve()
    evidence = (root / settings.evidence_dir).resolve()
    upload.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    return upload, evidence


def job_payload(job: VideoJob) -> dict:
    return {"id": job.id, "filename": job.filename, "status": job.status, "progress": job.progress,
            "frames_processed": job.frames_processed, "error": job.error, "camera_id": job.camera_id}


def process_video(job_id: str) -> None:
    db = SessionLocal()
    capture = None
    try:
        import cv2
        import torch
        from ultralytics import YOLO

        job = db.get(VideoJob, job_id)
        if not job:
            return
        job.status = "PROCESSING"
        job.progress = 1
        db.commit()
        configured = {item.name: item.value for item in db.scalars(select(ModelConfiguration)).all()}
        confidence_threshold = min(0.99, max(0.05, float(configured.get("detection_confidence", settings.detection_confidence))))
        crowd_threshold = min(500, max(2, int(configured.get("crowd_threshold", settings.crowd_threshold))))
        frame_interval = min(300, max(1, int(configured.get("frame_interval", settings.frame_interval))))
        capture = cv2.VideoCapture(job.stored_path)
        if not capture.isOpened():
            raise ValueError("OpenCV could not decode this video. Try a valid MP4 or AVI file.")

        total = max(int(capture.get(cv2.CAP_PROP_FRAME_COUNT)), 1)
        fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
        model_path = Path(__file__).resolve().parents[2] / settings.yolo_model_path
        if not model_path.is_file():
            raise FileNotFoundError(f"YOLO model not found at {model_path}. Run scripts/download-model.py first.")
        model = YOLO(str(model_path))
        specialized_models, model_warnings = load_specialized_models(model_path.parent, YOLO)
        for warning in model_warnings:
            logger.warning("Optional video detector unavailable: %s", warning)
        device = 0 if torch.cuda.is_available() else "cpu"
        zones = list(db.scalars(select(RestrictedZone).where(RestrictedZone.camera_id == job.camera_id, RestrictedZone.active.is_(True)))) if job.camera_id else []
        camera = db.get(Camera, job.camera_id) if job.camera_id else None
        seen: set[str] = set()
        frame_index = 0
        sampled = 0
        upload_root, evidence_root = _paths()

        while True:
            ok, frame = capture.read()
            if not ok:
                break
            frame_index += 1
            if frame_index % frame_interval:
                continue
            sampled += 1
            height, width = frame.shape[:2]
            result = model.predict(frame, conf=confidence_threshold, imgsz=640, device=device, verbose=False)[0]
            people = []
            events = []
            for box in result.boxes:
                class_id = int(box.cls[0])
                class_name = str(model.names.get(class_id, class_id)).lower()
                x1, y1, x2, y2 = [float(value) for value in box.xyxy[0].tolist()]
                confidence = float(box.conf[0])
                bounds = [x1, y1, x2, y2]
                if class_id == 0:
                    people.append((x1, y1, x2, y2, confidence))
                elif class_name in {"knife", "baseball bat"}:
                    events.append({"category": "POTENTIAL_WEAPON", "severity": "MEDIUM", "confidence": confidence,
                                   "description": f"COCO object detector labeled this object {class_name!r}. Visual classification may be wrong; human review is required. No person identity or intent is inferred.",
                                   "model_name": "YOLO11n COCO object detector", "label": class_name, "bounds": bounds})

            if len(people) >= crowd_threshold:
                events.append({"category": "CROWD", "severity": "MEDIUM", "confidence": min(0.99, len(people) / max(crowd_threshold * 1.5, 1)),
                               "description": "Crowd threshold exceeded; estimate based on detected people.", "model_name": "YOLO11n + campus crowd rule", "bounds": None})
            for x1, y1, x2, y2, confidence in people:
                cx, cy = ((x1 + x2) / 2 / width, (y1 + y2) / 2 / height)
                for zone in zones:
                    if zone.x1 <= cx <= zone.x2 and zone.y1 <= cy <= zone.y2:
                        events.append({"category": "RESTRICTED_ENTRY", "severity": "HIGH", "confidence": confidence,
                                       "description": f"Person detected in restricted zone: {zone.name}.", "model_name": "YOLO11n + campus zone rule",
                                       "label": zone.name, "bounds": [x1, y1, x2, y2]})
                        break
                # Aspect ratio is a weak posture cue, not a validated fall classifier.
                box_width, box_height = x2 - x1, y2 - y1
                if box_width > box_height * 1.35:
                    events.append({"category": "FALL", "severity": "LOW", "confidence": min(0.55, confidence * 0.6),
                                   "description": "Experimental horizontal-person posture cue; requires human review.", "model_name": "Experimental YOLO11n posture heuristic",
                                   "bounds": [x1, y1, x2, y2]})

            events.extend(detect_specialized_candidates(frame, specialized_models, confidence_threshold, device))
            for event in events:
                category = event["category"]
                if category in seen:
                    continue
                seen.add(category)
                timestamp = frame_index / fps
                evidence = evidence_root / f"{job.id}-{category.lower()}.jpg"
                annotated = result.plot()
                if event.get("bounds"):
                    x1, y1, x2, y2 = [int(value) for value in event["bounds"]]
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), (25, 45, 220), 2)
                    label = f"{event.get('label', category)} {event['confidence']:.2f}"
                    cv2.putText(annotated, label, (x1, max(y1 - 8, 18)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (25, 45, 220), 2, cv2.LINE_AA)
                cv2.imwrite(str(evidence), annotated)
                incident = Incident(category=category, severity=event["severity"], confidence=event["confidence"],
                                    description=event["description"], location=camera.location if camera else "Uploaded video",
                                    camera_id=job.camera_id, video_id=job.id, video_timestamp=timestamp,
                                    evidence_path=str(evidence), model_name=event["model_name"])
                db.add(incident)
                db.flush()
                db.add(IncidentEvent(incident_id=incident.id, event="DETECTED", detail="Candidate generated by video analysis."))
                recipients = db.scalars(select(User).where(User.role.in_(["ADMIN", "OFFICER"]), User.active.is_(True))).all()
                for recipient in recipients:
                    db.add(Notification(user_id=recipient.id, incident_id=incident.id, title=f"{category.replace('_', ' ').title()} candidate", message=f"{incident.location} · human review required"))
                db.commit()
                for recipient in recipients:
                    hub.publish_user(recipient.id, {"type": "incident_candidate", "incident_id": incident.id, "category": category, "severity": incident.severity})

            job = db.get(VideoJob, job_id)
            if job:
                job.frames_processed = sampled
                job.progress = min(99, int(frame_index / total * 100))
                db.commit()

        job = db.get(VideoJob, job_id)
        if job:
            job.status = "COMPLETED"
            job.progress = 100
            job.frames_processed = sampled
            db.commit()
    except Exception as exc:
        logger.exception("Video analysis failed for job %s", job_id)
        job = db.get(VideoJob, job_id)
        if job:
            job.status = "FAILED"
            job.error = str(exc)[:500]
            db.commit()
    finally:
        if capture is not None:
            capture.release()
        db.close()
