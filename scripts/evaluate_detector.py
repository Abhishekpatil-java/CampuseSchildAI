import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml
from ultralytics import YOLO


WORKSPACE = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description="Evaluate a detector on a labeled held-out test split.")
    parser.add_argument("--data", type=Path, required=True, help="Dataset YAML defining train, val, and test")
    parser.add_argument("--weights", type=Path, required=True, help="Detector checkpoint to evaluate")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--output", type=Path, default=WORKSPACE / "ai_engine" / "evaluation")
    args = parser.parse_args()

    if not args.data.is_file() or not args.weights.is_file():
        raise SystemExit("Both --data and --weights must point to existing files.")
    dataset = yaml.safe_load(args.data.read_text(encoding="utf-8")) or {}
    if not all(dataset.get(split) for split in ("train", "val", "test")):
        raise SystemExit("Dataset YAML must define independent train, val, and test splits.")

    model = YOLO(str(args.weights.resolve()))
    metrics = model.val(data=str(args.data.resolve()), split="test", imgsz=args.imgsz,
                        device=args.device, project=str(args.output), name="held-out-test", exist_ok=True)
    box = metrics.box
    report = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "weights": str(args.weights.resolve()),
        "dataset_yaml": str(args.data.resolve()),
        "split": "test",
        "class_names": {str(key): value for key, value in model.names.items()},
        "precision": float(box.mp),
        "recall": float(box.mr),
        "map50": float(box.map50),
        "map50_95": float(box.map),
        "per_class_map50_95": [float(value) for value in box.maps],
        "results_dir": str(metrics.save_dir),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    report_path = args.output / f"{args.weights.stem}-{timestamp}-held-out-test.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Report saved to {report_path}")


if __name__ == "__main__":
    main()
