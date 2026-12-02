import re

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import (
    CallingStationId, DeviceGroup, Nas, NasPermission, RadCheck, RadUser,
)


def _login(client):
    page = client.get("/login")
    token = re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)
    response = client.post("/login", data={
        "username": "test-admin", "password": "test-password", "csrf_token": token,
    }, follow_redirects=False)
    assert response.status_code == 303
    return client.cookies.get("session")


def _csrf(client):
    # The authenticated session carries the CSRF token embedded in the logout form.
    page = client.get("/")
    return re.search(r'name="csrf_token" value="([^"]+)"', page.text).group(1)


def test_user_ui_create_edit_disable_and_delete_syncs_radcheck():
    client = TestClient(app)
    _login(client)
    token = _csrf(client)
    with SessionLocal() as db:
        db.add(DeviceGroup(name="branch-a"))
        db.commit()

    created = client.post("/users/new", data={
        "csrf_token": token,
        "username": "ui-user",
        "password": "RadiusPass-123",
        "is_active": "1",
        "full_name": "Test User",
        "nas_permissions": "branch-a",
        "calling_station_ids": "AA:BB:CC:DD:EE:FF",
    }, follow_redirects=False)
    assert created.status_code == 303
    with SessionLocal() as db:
        user = db.query(RadUser).filter_by(username="ui-user").one()
        assert db.query(RadCheck).filter_by(username="ui-user", attribute="NT-Password").count() == 1
        assert db.query(NasPermission).filter_by(username="ui-user", devicegroup="branch-a").count() == 1
        assert db.query(CallingStationId).filter_by(username="ui-user").count() == 1
        user_id = user.id
        password_hash = user.password

    for path in ("/users/new", f"/users/{user_id}/edit"):
        page = client.get(path)
        assert page.status_code == 200, path
        assert password_hash not in page.text

    updated = client.post(f"/users/{user_id}/edit", data={
        "csrf_token": token,
        "username": "renamed-user",
        "is_active": "1",
        "full_name": "Updated User",
        "nas_permissions": "branch-a",
        "calling_station_ids": "AA:BB:CC:DD:EE:FF",
    }, follow_redirects=False)
    assert updated.status_code == 303
    with SessionLocal() as db:
        assert db.query(RadUser).filter_by(username="renamed-user").count() == 1
        assert db.query(RadCheck).filter_by(username="renamed-user", attribute="NT-Password").count() == 1
        assert db.query(NasPermission).filter_by(username="renamed-user", devicegroup="branch-a").count() == 1

    removed = client.post(f"/users/{user_id}/delete", data={"csrf_token": token}, follow_redirects=False)
    assert removed.status_code == 303
    with SessionLocal() as db:
        assert db.query(RadUser).filter_by(username="renamed-user").count() == 0
        assert db.query(RadCheck).filter_by(username="renamed-user").count() == 0
        assert db.query(NasPermission).filter_by(username="renamed-user").count() == 0
        assert db.query(CallingStationId).filter_by(username="renamed-user").count() == 0


def test_nas_ui_create_update_delete_hides_shared_secret():
    client = TestClient(app)
    _login(client)
    token = _csrf(client)
    with SessionLocal() as db:
        db.add(DeviceGroup(name="nas-group"))
        db.commit()

    created = client.post("/nas/new", data={
        "csrf_token": token, "nasname": "192.0.2.10", "shortname": "edge-ap",
        "device_group": "nas-group", "type": "other", "ports": "0",
        "secret": "temporary-shared-secret", "description": "test device",
    }, follow_redirects=False)
    assert created.status_code == 303
    with SessionLocal() as db:
        nas = db.query(Nas).filter_by(nasname="192.0.2.10").one()
        nas_id = nas.id
        assert nas.secret == "temporary-shared-secret"

    for path in ("/nas/new", f"/nas/{nas_id}/edit"):
        page = client.get(path)
        assert page.status_code == 200, path
        assert "temporary-shared-secret" not in page.text

    listing = client.get("/nas")
    assert "temporary-shared-secret" not in listing.text
    updated = client.post(f"/nas/{nas_id}/edit", data={
        "csrf_token": token, "nasname": "192.0.2.10", "shortname": "edge-ap-2",
        "device_group": "nas-group", "type": "other", "ports": "0",
        "secret": "", "description": "updated device",
    }, follow_redirects=False)
    assert updated.status_code == 303
    with SessionLocal() as db:
        nas = db.get(Nas, nas_id)
        assert nas.shortname == "edge-ap-2"
        assert nas.secret == "temporary-shared-secret"

    removed = client.post(f"/nas/{nas_id}/delete", data={"csrf_token": token}, follow_redirects=False)
    assert removed.status_code == 303
    with SessionLocal() as db:
        assert db.get(Nas, nas_id) is None


def test_post_without_csrf_is_rejected_and_changes_nothing():
    client = TestClient(app)
    _login(client)
    response = client.post("/users/new", data={
        "username": "no-csrf-user", "password": "RadiusPass-123", "is_active": "1",
    }, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    with SessionLocal() as db:
        assert db.query(RadUser).filter_by(username="no-csrf-user").count() == 0
