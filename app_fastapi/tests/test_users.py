from fastapi.testclient import TestClient

from app.main import app


def test_create_and_list_user():
    client = TestClient(app)
    r = client.post("/api/users", json={"username": "alice", "password": "secret"})
    assert r.status_code == 201
    assert r.json()["username"] == "alice"
    r2 = client.get("/api/users")
    assert r2.status_code == 200
    assert any(u["username"] == "alice" for u in r2.json())


def test_duplicate_user_conflict():
    client = TestClient(app)
    client.post("/api/users", json={"username": "bob", "password": "secret"})
    r = client.post("/api/users", json={"username": "bob", "password": "secret"})
    assert r.status_code == 409