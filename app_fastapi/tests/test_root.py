from fastapi.testclient import TestClient

from app.main import app


def test_root_opens_admin_login():
    client = TestClient(app)
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"].endswith("/login")
    login = client.get("/login")
    assert login.status_code == 200


def test_legacy_admin_paths_redirect_to_root_admin():
    client = TestClient(app)
    response = client.get("/admin/login", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"


def test_admin_login_sets_authenticated_session():
    client = TestClient(app)
    response = client.post(
        "/login",
        data={"username": "test-admin", "password": "test-password"},
        follow_redirects=False,
    )
    assert response.status_code in (302, 303)
    assert "session" in response.cookies