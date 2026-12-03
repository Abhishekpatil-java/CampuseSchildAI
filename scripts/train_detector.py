import argparse
import shutil
from datetime import datetime
from pathlib import Path

import yaml
from ultralytics import YOLO


WORKSPACE = Path(__file__).resolve().parents[1]
INSTALL_TARGETS = {
    "fire-smoke-yolov8n.pt": {"fire", "smoke"},
    "weapon-detection-yolov8n.pt": {"gun", "firearm", "pistol", "rifle", "knife", "dagger", "grenade", "explosion", "explosive"},
}


def load_dataset(path: Path) -> dict:
    if not path.is_file():
        raise SystemExit(f"Dataset YAML not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not all(data.get(split) for split in ("train", "val", "test")):
        raise SystemExit("Dataset YAML must define separate train, val, and test splits.")
    names = data.get("names")
    if isinstance(names, dict):
        class_ids = sorted(names)
        if class_ids != list(range(len(class_ids))):
            raise SystemExit("Dataset class IDs must be contiguous and start at 0.")
        labels = [str(names[index]).strip().lower() for index in class_ids]
    elif isinstance(names, list):
        labels = [str(name).strip().lower() for name in names]
    else:
        raise SystemExit("Dataset YAML must define class names as a list or indexed mapping.")
    if not labels or any(not name for name in labels):
        raise SystemExit("Dataset class names must be non-empty.")
    return {**data, "names": labels}


def main():
    parser = argparse.ArgumentParser(description="Fine-tune a YOLO detector using an authorized, labeled dataset.")
    parser.add_argument("--data", type=Path, required=True, help="Dataset YAML with independent train/val/test splits")
    parser.add_argument("--weights", type=Path, required=True, help="Base or specialist .pt weights")
    parser.add_argument("--name", required=True, help="Run name")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="cpu", help="cpu, 0, or another supported torch device")
    parser.add_argument("--install-as", choices=sorted(INSTALL_TARGETS), help="Explicitly replace an app detector after class-name validation")
    args = parser.parse_args()

    dataset_path = args.data.resolve()
    model_path = args.weights.resolve()
    if not model_path.is_file():
        raise SystemExit(f"Weights not found: {model_path}")
    dataset = load_dataset(dataset_path)
    if args.epochs < 1 or args.imgsz < 64 or args.batch < 1:
        raise SystemExit("epochs, imgsz, and batch must be positive values.")

    model = YOLO(str(model_path))
    model.train(data=str(dataset_path), epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
                device=args.device, project=str(WORKSPACE / "ai_engine" / "training" / "runs"),
                name=args.name, exist_ok=False, seed=42, deterministic=True)
    best = Path(model.trainer.save_dir) / "weights" / "best.pt"
    if not best.is_file():
        raise SystemExit(f"Training finished without a best checkpoint at {best}")

    trained = YOLO(str(best))
    trained_names = {str(name).strip().lower() for name in trained.names.values()}
    if trained_names != set(dataset["names"]):
        raise SystemExit("Checkpoint classes do not match the dataset YAML class names.")

    print(f"Training checkpoint saved: {best}")
    print("Do not report accuracy from the training/validation split; run scripts/evaluate_detector.py on the held-out test split.")
    if args.install_as:
        allowed = INSTALL_TARGETS[args.install_as]
        if args.install_as == "fire-smoke-yolov8n.pt":
            compatible = trained_names == allowed
        else:
            compatible = trained_names.issubset(allowed) and bool(trained_names & {"gun", "firearm", "pistol", "rifle", "knife", "dagger", "grenade", "explosion", "explosive"})
        if not compatible:
            raise SystemExit(f"Class names are not compatible with {args.install_as}: {sorted(trained_names)}")
        destination = WORKSPACE / "ai_engine" / "models" / args.install_as
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            backup = destination.with_name(f"{destination.stem}.before-training-{datetime.now().strftime('%Y%m%d-%H%M%S')}{destination.suffix}")
            shutil.copy2(destination, backup)
            print(f"Previous active weights backed up to {backup}")
        shutil.copy2(best, destination)
        print(f"Installed explicitly to {destination}; restart the backend before inference.")


if __name__ == "__main__":
    main()
