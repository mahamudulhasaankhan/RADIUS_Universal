from fastapi.testclient import TestClient

from app.main import app


def test_create_and_list_user():
    client = TestClient(app)
    r = client.post("/api/users", auth=("test-admin", "test-password"), json={"username": "alice", "password": "secret"})
    assert r.status_code == 201
    assert r.json()["username"] == "alice"
    r2 = client.get("/api/users", auth=("test-admin", "test-password"))
    assert r2.status_code == 200
    assert any(u["username"] == "alice" for u in r2.json())


def test_duplicate_user_conflict():
    client = TestClient(app)
    client.post("/api/users", auth=("test-admin", "test-password"), json={"username": "bob", "password": "secret"})
    r = client.post("/api/users", auth=("test-admin", "test-password"), json={"username": "bob", "password": "secret"})
    assert r.status_code == 409


def test_auth_verify_uses_nt_hash():
    client = TestClient(app)
    client.post("/api/users", auth=("test-admin", "test-password"), json={"username": "verify-me", "password": "RadiusPass123"})
    good = client.post("/api/auth/verify", auth=("test-admin", "test-password"), json={"username": "verify-me", "password": "RadiusPass123"})
    bad = client.post("/api/auth/verify", auth=("test-admin", "test-password"), json={"username": "verify-me", "password": "wrong"})
    assert good.status_code == 200 and good.json()["ok"] is True
    assert bad.status_code == 200 and bad.json()["ok"] is False