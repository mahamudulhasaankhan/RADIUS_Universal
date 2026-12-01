from fastapi.testclient import TestClient

from app.main import app


def test_root_redirects_to_admin():
    response = TestClient(app).get("/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/admin/"
