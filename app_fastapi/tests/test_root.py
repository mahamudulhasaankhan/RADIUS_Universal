import re

from fastapi.testclient import TestClient

from app.main import app


def test_root_requires_login_then_shows_dashboard():
    client = TestClient(app)
    css = client.get("/assets/admin.css")
    assert css.status_code == 200 and "--navy" in css.text
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"
    login = client.get("/login")
    assert login.status_code == 200
    assert "RADIUS Manager" in login.text


def test_legacy_admin_paths_redirect_to_root_admin():
    client = TestClient(app)
    response = client.get("/admin/login", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"


def test_admin_login_sets_authenticated_session():
    client = TestClient(app)
    page = client.get("/login")
    token = re.search(r'name="csrf_token" value="([^"]+)"', page.text)
    assert token
    response = client.post(
        "/login",
        data={
            "username": "test-admin",
            "password": "test-password",
            "csrf_token": token.group(1),
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "session" in response.cookies
    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert "Total users" in dashboard.text


def test_preview_pages_render_read_only():
    client = TestClient(app)
    page = client.get("/login")
    token = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)
    client.post("/login", data={
        "username": "test-admin", "password": "test-password", "csrf_token": token,
    })
    for path in ("/users", "/nas", "/permissions", "/device-groups", "/calling-stations", "/sessions", "/accounting", "/settings"):
        response = client.get(path)
        assert response.status_code == 200, path
    assert "Shared secrets are hidden" in client.get("/nas").text
    assert "Password hashes are never shown" in client.get("/users").text
    css = client.get("/assets/admin.css")
    assert css.status_code == 200
    assert "--navy" in css.text
