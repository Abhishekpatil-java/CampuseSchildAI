from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.auth import hash_password
from app.database import Base, get_db
from app.main import app
from app.models import User, VideoJob
import app.video as video


MODEL_PATH = Path(__file__).resolve().parents[2] / "ai_engine" / "models" / "yolo11n.pt"


@pytest.mark.skipif(not MODEL_PATH.is_file(), reason="Run scripts/download-model.py for the real model integration check")
def test_video_job_runs_opencv_and_yolo_on_sampled_frames(tmp_path, monkeypatch):
    video_path = tmp_path / "sample.avi"
    writer = cv2.VideoWriter(str(video_path), cv2.VideoWriter_fourcc(*"MJPG"), 8, (320, 240))
    assert writer.isOpened()
    for _ in range(24):
        writer.write(np.zeros((240, 320, 3), dtype=np.uint8))
    writer.release()

    engine = create_engine(f"sqlite:///{tmp_path / 'video-test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    job_id = str(uuid4())
    with TestingSession() as db:
        db.add(VideoJob(id=job_id, filename=video_path.name, stored_path=str(video_path)))
        db.commit()
    monkeypatch.setattr(video, "SessionLocal", TestingSession)

    video.process_video(job_id)

    with TestingSession() as db:
        job = db.get(VideoJob, job_id)
        assert job.status == "COMPLETED"
        assert job.progress == 100
        assert job.frames_processed == 2
    engine.dispose()


@pytest.mark.skipif(not MODEL_PATH.is_file(), reason="Run scripts/download-model.py for the real model integration check")
def test_video_upload_analyze_and_status_api(tmp_path, monkeypatch):
    video_path = tmp_path / "api-sample.avi"
    writer = cv2.VideoWriter(str(video_path), cv2.VideoWriter_fourcc(*"MJPG"), 8, (320, 240))
    assert writer.isOpened()
    for _ in range(24):
        writer.write(np.zeros((240, 320, 3), dtype=np.uint8))
    writer.release()

    engine = create_engine(f"sqlite:///{tmp_path / 'api-video-test.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with TestingSession() as db:
        db.add(User(email="pipeline@example.com", name="Pipeline Admin", password_hash=hash_password("Pipeline-test-Password-123!"), role="ADMIN"))
        db.commit()

    def override_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    monkeypatch.setattr(video, "SessionLocal", TestingSession)
    app.dependency_overrides[get_db] = override_db
    upload_path = None
    try:
        with TestClient(app) as client:
            login = client.post("/api/auth/login", data={"username": "pipeline@example.com", "password": "Pipeline-test-Password-123!"})
            assert login.status_code == 200
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            uploaded = client.post("/api/videos/upload", headers=headers, files={"file": ("api-sample.avi", video_path.read_bytes(), "video/x-msvideo")})
            assert uploaded.status_code == 201
            job_id = uploaded.json()["id"]
            upload_path = Path(__file__).resolve().parents[2] / "storage" / "uploads" / f"{job_id}.avi"

            queued = client.post(f"/api/videos/{job_id}/analyze", headers=headers)
            assert queued.status_code == 202
            status = client.get(f"/api/videos/{job_id}/status", headers=headers)
            assert status.status_code == 200
            assert status.json()["status"] == "COMPLETED"
            assert status.json()["frames_processed"] == 2
    finally:
        app.dependency_overrides.clear()
        if upload_path:
            upload_path.unlink(missing_ok=True)
        engine.dispose()
