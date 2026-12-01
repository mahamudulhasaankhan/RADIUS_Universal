from fastapi.testclient import TestClient

from app.main import app


def test_api_requires_admin_auth():
    client = TestClient(app)
    response = client.get("/api/users")
    assert response.status_code == 401


def test_auth_verify_requires_admin_auth():
    client = TestClient(app)
    response = client.post("/api/auth/verify", json={"username": "alice", "password": "pw"})
    assert response.status_code == 401