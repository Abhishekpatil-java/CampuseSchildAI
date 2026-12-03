# AI Models and Detection Limits

## Installed models

| Model | Classes used | Source and license | Role |
| --- | --- | --- | --- |
| Ultralytics YOLO11n | COCO `person`, `knife`, `baseball bat` | Official Ultralytics asset `yolo11n.pt`; Ultralytics package is AGPL-3.0 | Person counting, zone checks, and possible knife/bat object candidates |
| YOLOv8n fire/smoke | `fire`, `smoke` | `rabahdev/fire-smoke-yolov8n`, pinned revision `13017fe8af477c25f5298d168e2dfede4b000753`; AGPL-3.0; model card says D-Fire fine-tune | Experimental fire/smoke candidate labels |
| YOLOv8n weapon-object | `Gun`, `explosion`, `grenade`, `knife` | `akhil0238/Weapon_Detection`, pinned revision `2c91b7182be3ee090ee641a678187b8523729f41`; model card declares MIT, but training-data provenance/license is unclear | Experimental possible-weapon/explosion object candidates |

Download and verify the base and specialist weights with `scripts\\download-model.cmd`. The script checks pinned artifact sizes, class names, model loading, and a blank-frame CPU inference. Weight files are kept under `ai_engine/models` and excluded from source control. Review the current code, model, and dataset licenses before redistribution or commercial use.

## Candidate behavior

- **Crowd:** person boxes in one sampled frame reach the configured `CROWD_THRESHOLD`; this is a raw count, not calibrated density or occupancy.
- **Restricted entry:** the detected person's box center is inside an administrator-defined normalized rectangular camera zone.
- **Possible weapon-like object:** COCO labels `knife`/`baseball bat`, or specialist labels for gun, knife, grenade, and explosion. This only reports an object-class label. It does not establish that an object is real, dangerous, held by a person, or evidence of intent.
- **Fire and smoke:** specialist model labels create candidates. They are not verified alarms, and the published model-card metrics have not been independently reproduced on campus footage.
- **Fall:** the existing single-frame horizontal-person cue is experimental and can be wrong.
- **Fighting:** no fighting/action recognition model is configured.

Candidate detections are deduplicated to one incident per category per video job, with a video timestamp and annotated evidence frame. A security officer must verify or reject every candidate. Severity is a default review priority and must not be interpreted as a validated emergency assessment. No face recognition, identity matching, intent inference, or automatic emergency-service contact is performed.

## Validation and deployment limits

The checked-in automated tests validate model loading, CPU inference, upload processing, label-to-category mapping, and the review workflow. A pedestrian sample demonstrated COCO person detections; this is not a precision/recall evaluation. No campus-specific labeled evaluation set was provided, so no accuracy, false-positive, or false-negative rate is claimed for any specialist detector.

Before operational use, evaluate each model on authorized footage covering camera angles, lighting, distances, occlusions, and campus activities; establish per-class thresholds and escalation policy; review dataset/model licenses; and require a human operator to inspect evidence. Specialist models are research/demo candidates only, not production safety controls.

## Train and evaluate with local data

No campus dataset is included. Only use footage you are authorized to process, with faces/identities minimized where practical. Label every target object in YOLO detection format and create separate `train`, `val`, and `test` sets. Split by camera and recording session (not adjacent frames from one clip) to avoid leakage. Include hard negatives and representative day/night, lighting, distance, occlusion, weather, and camera-angle conditions. Keep the dataset outside Git; `ai_engine/datasets/` and generated run directories are ignored.

Start from the appropriate pinned detector, copy `ai_engine/training/campus-dataset.yaml.example` outside the repository, and edit its data path/class names to match the detector being tuned. Example for the fire/smoke classes:

```powershell
backend\.venv\Scripts\python.exe scripts\train_detector.py --data C:\campus-data\fire-smoke.yaml --weights ai_engine\models\fire-smoke-yolov8n.pt --name campus-fire-smoke-v1 --epochs 100 --device cpu
backend\.venv\Scripts\python.exe scripts\evaluate_detector.py --data C:\campus-data\fire-smoke.yaml --weights ai_engine\training\runs\campus-fire-smoke-v1\weights\best.pt --device cpu
```

For GPU training, use `--device 0` only when PyTorch reports a compatible CUDA GPU. Review the held-out test metrics and confusion matrix; do not tune and report on the same split. Only after independent review, you may add `--install-as fire-smoke-yolov8n.pt` or `--install-as weapon-detection-yolov8n.pt` to the training command. The installer checks class names and replaces the active weight at that target, so retain backups and restart the API afterward.

Detection-object training does not produce a fighting/action model. Fighting recognition needs a separately designed temporal classifier and labeled clips with hard negatives; it must not be inferred from the presence of a weapon or person appearance. No accuracy target across “all conditions” can be claimed until a representative, consented evaluation dataset is measured.
