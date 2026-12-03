from pathlib import Path


SPECIALIZED_MODELS = (
    ("fire_smoke", "fire-smoke-yolov8n.pt", "YOLOv8 fire/smoke D-Fire fine-tune"),
    ("weapons", "weapon-detection-yolov8n.pt", "YOLOv8 experimental object detector"),
)


def load_specialized_models(model_dir: Path, yolo_class):
    models = []
    warnings = []
    for detector_type, filename, display_name in SPECIALIZED_MODELS:
        model_path = model_dir / filename
        if not model_path.is_file():
            warnings.append(f"{filename} is not installed")
            continue
        try:
            models.append((detector_type, display_name, yolo_class(str(model_path))))
        except Exception as exc:
            warnings.append(f"{filename} could not load: {type(exc).__name__}")
    return models, warnings


def candidate_category(detector_type: str, label: str) -> str | None:
    normalized = label.strip().lower().replace("_", " ")
    if detector_type == "fire_smoke":
        return normalized.upper() if normalized in {"fire", "smoke"} else None
    if detector_type == "weapons":
        if normalized in {"gun", "firearm", "pistol", "rifle", "knife", "dagger", "grenade"}:
            return "POTENTIAL_WEAPON"
        if normalized in {"explosion", "explosive"}:
            return "EXPLOSION"
    return None


def detect_specialized_candidates(frame, models, confidence: float, device: int | str) -> list[dict]:
    candidates = []
    for detector_type, display_name, detector in models:
        result = detector.predict(frame, conf=confidence, imgsz=640, device=device, verbose=False)[0]
        for box in result.boxes:
            class_id = int(box.cls[0])
            label = str(detector.names.get(class_id, class_id))
            category = candidate_category(detector_type, label)
            if not category:
                continue
            score = float(box.conf[0])
            bounds = [float(value) for value in box.xyxy[0].tolist()]
            candidates.append({
                "category": category,
                "severity": "MEDIUM",
                "confidence": score,
                "description": f"Experimental model labeled this frame as {label!r}. Visual classification may be wrong; human review is required. No person identity or intent is inferred.",
                "model_name": display_name,
                "label": label,
                "bounds": bounds,
            })
    return candidates
