import hashlib
import os
from pathlib import Path

import requests
import numpy as np
from ultralytics import YOLO


WORKSPACE = Path(__file__).resolve().parents[1]
MODEL_DIR = WORKSPACE / "ai_engine" / "models"
MODELS = [
    {
        "name": "fire-smoke-yolov8n.pt",
        "repo": "rabahdev/fire-smoke-yolov8n",
        "revision": "13017fe8af477c25f5298d168e2dfede4b000753",
        "file": "best.pt",
        "size": 6_229_802,
        "classes": {"fire", "smoke"},
        "license": "AGPL-3.0",
    },
    {
        "name": "weapon-detection-yolov8n.pt",
        "repo": "akhil0238/Weapon_Detection",
        "revision": "2c91b7182be3ee090ee641a678187b8523729f41",
        "file": "weights/best.pt",
        "size": 6_251_747,
        "classes": {"gun", "explosion", "grenade", "knife"},
        "license": "MIT (model card); dataset provenance requires independent review",
    },
]


def download(model: dict) -> Path:
    destination = MODEL_DIR / model["name"]
    if destination.exists() and destination.stat().st_size == model["size"]:
        return destination
    url = f"https://huggingface.co/{model['repo']}/resolve/{model['revision']}/{model['file']}"
    temporary = destination.with_suffix(destination.suffix + ".part")
    digest = hashlib.sha256()
    size = 0
    response = requests.get(url, stream=True, timeout=(20, 180))
    response.raise_for_status()
    try:
        with temporary.open("wb") as output:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    output.write(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        if size != model["size"]:
            raise RuntimeError(f"Unexpected size for {model['name']}: got {size}, expected {model['size']} bytes")
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    print(f"Downloaded {model['name']} ({size:,} bytes; SHA-256 {digest.hexdigest()})")
    return destination


def verify(model: dict, path: Path) -> None:
    detector = YOLO(str(path))
    labels = {str(label).lower() for label in detector.names.values()}
    if not model["classes"].issubset(labels):
        raise RuntimeError(f"{model['name']} class mismatch: found {sorted(labels)}")
    detector.predict(np.zeros((320, 320, 3), dtype=np.uint8), device="cpu", verbose=False)
    print(f"Verified {model['name']} on CPU; classes: {', '.join(sorted(labels))}; license note: {model['license']}")


def main():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for model in MODELS:
        path = download(model)
        verify(model, path)
    print("These specialist models produce candidate object labels only. They are not validated for campus deployment and require human review.")


if __name__ == "__main__":
    main()
