import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import hash_password
from app.database import Base, get_db
from app.main import app
from app.models import User


@pytest.fixture()
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    db = TestingSession()
    db.add_all([
        User(email="admin@campus.test", name="Campus Admin", password_hash=hash_password("Admin-password-123!"), role="ADMIN"),
        User(email="responder@campus.test", name="Campus Responder", password_hash=hash_password("Responder-password-123!"), role="RESPONDER"),
    ])
    db.commit()
    db.close()

    def override_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def login(client: TestClient, email: str, password: str) -> str:
    response = client.post("/api/auth/login", data={"username": email, "password": password})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_registration_cannot_escalate_role(client: TestClient):
    response = client.post("/api/auth/register", json={
        "email": "new@example.com", "name": "New User", "password": "Long-password-123!", "role": "ADMIN"
    })
    assert response.status_code == 201
    assert response.json()["role"] == "VIEWER"


def test_admin_can_verify_and_assign_responder(client: TestClient):
    admin = login(client, "admin@campus.test", "Admin-password-123!")
    headers = {"Authorization": f"Bearer {admin}"}
    created = client.post("/api/incidents", headers=headers, json={
        "category": "ACCIDENT", "severity": "HIGH", "description": "Slip reported by staff", "location": "North Hall"
    })
    assert created.status_code == 201
    incident_id = created.json()["id"]
    assert client.patch(f"/api/incidents/{incident_id}/verify", headers=headers, json={"note": "Reviewed evidence"}).json()["status"] == "VERIFIED"
    assigned = client.post(f"/api/incidents/{incident_id}/assign", headers=headers, json={"responder_id": 2})
    assert assigned.status_code == 201
    assert assigned.json()["status"] == "ASSIGNED"
    assert client.get("/api/notifications", headers={"Authorization": f"Bearer {login(client, 'responder@campus.test', 'Responder-password-123!')}"}).json()[0]["title"] == "New response assignment"


def test_viewer_cannot_review_incidents(client: TestClient):
    client.post("/api/auth/register", json={"email": "viewer@example.com", "name": "View User", "password": "Viewer-password-123!"})
    token = login(client, "viewer@example.com", "Viewer-password-123!")
    response = client.get("/api/incidents", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_detection_settings_are_persisted_and_admin_only(client: TestClient):
    admin = login(client, "admin@campus.test", "Admin-password-123!")
    admin_headers = {"Authorization": f"Bearer {admin}"}
    updated = client.put("/api/settings/detection", headers=admin_headers, json={
        "detection_confidence": 0.6, "crowd_threshold": 12, "frame_interval": 24
    })
    assert updated.status_code == 200
    assert updated.json() == {"detection_confidence": 0.6, "crowd_threshold": 12, "frame_interval": 24}
    assert client.get("/api/settings/detection", headers=admin_headers).json()["frame_interval"] == 24

    client.post("/api/auth/register", json={"email": "settings-viewer@example.com", "name": "Settings Viewer", "password": "Viewer-password-123!"})
    viewer = login(client, "settings-viewer@example.com", "Viewer-password-123!")
    assert client.get("/api/settings/detection", headers={"Authorization": f"Bearer {viewer}"}).status_code == 403


def test_rtsp_camera_registration_keeps_url_out_of_api_responses(client: TestClient):
    token = login(client, "admin@campus.test", "Admin-password-123!")
    headers = {"Authorization": f"Bearer {token}"}
    source_uri = "rtsp://operator:do-not-log-this@192.168.1.40:554/live"
    created = client.post("/api/cameras", headers=headers, json={
        "name": "Phone camera", "location": "North Hall", "source_type": "RTSP", "source_uri": source_uri
    })
    assert created.status_code == 201
    camera_id = created.json()["id"]
    assert "source_uri" not in created.json()
    listed = client.get("/api/cameras", headers=headers)
    assert listed.status_code == 200
    assert source_uri not in listed.text
    assert listed.json()[0]["id"] == camera_id


def test_live_camera_routes_require_staff_role(client: TestClient):
    client.post("/api/auth/register", json={"email": "live-viewer@example.com", "name": "Live Viewer", "password": "Viewer-password-123!"})
    token = login(client, "live-viewer@example.com", "Viewer-password-123!")
    response = client.get("/api/cameras/1/live/status", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


def test_assignment_lifecycle(client: TestClient):
    admin = login(client, "admin@campus.test", "Admin-password-123!")
    admin_headers = {"Authorization": f"Bearer {admin}"}
    incident = client.post("/api/incidents", headers=admin_headers, json={
        "category": "FALL", "severity": "MEDIUM", "description": "Candidate reviewed", "location": "Library"
    }).json()
    client.patch(f"/api/incidents/{incident['id']}/verify", headers=admin_headers, json={})
    assignment = client.post(f"/api/incidents/{incident['id']}/assign", headers=admin_headers, json={"responder_id": 2}).json()
    responder = login(client, "responder@campus.test", "Responder-password-123!")
    responder_headers = {"Authorization": f"Bearer {responder}"}
    for next_status, expected in [("ACKNOWLEDGED", "ACKNOWLEDGED"), ("RESPONDING", "RESPONDING"), ("RESOLVED", "RESOLVED")]:
        response = client.patch(f"/api/assignments/{assignment['id']}/status", headers=responder_headers, json={"status": next_status})
        assert response.status_code == 200
        assert response.json()["incident_status"] == expected


def test_health_and_security_headers(client: TestClient):
    response = client.get("/health")
    assert response.json()["status"] == "ok"
    assert response.headers["x-frame-options"] == "DENY"
