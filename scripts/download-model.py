import os
from pathlib import Path

import numpy as np
from ultralytics import YOLO


workspace = Path(__file__).resolve().parents[1]
model_dir = workspace / "ai_engine" / "models"
model_dir.mkdir(parents=True, exist_ok=True)
os.chdir(model_dir)
model_path = model_dir / "yolo11n.pt"
model = YOLO(str(model_path) if model_path.exists() else "yolo11n.pt")
model.predict(np.zeros((320, 320, 3), dtype=np.uint8), device="cpu", verbose=False)
print(f"Model loaded and CPU inference completed: {model_path}")
print("Classes: " + ", ".join(model.names.values()))
