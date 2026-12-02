import re

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import DeviceGroup, Nas, NasPermission, RadGroupReply, RadUser, SiteSettings


def _login_and_csrf():
    client = TestClient(app)
    login_page = client.get("/login")
    token = re.search(r'name="csrf_token" value="([^"]+)"', login_page.text).group(1)
    response = client.post("/login", data={
        "username": "test-admin", "password": "test-password", "csrf_token": token,
    }, follow_redirects=False)
    assert response.status_code == 303
    dashboard = client.get("/")
    csrf = re.search(r'name="csrf_token" value="([^"]+)"', dashboard.text).group(1)
    return client, csrf


def test_device_group_profile_permission_and_site_settings_crud():
    client, csrf = _login_and_csrf()

    group_response = client.post("/device-groups/new", data={"csrf_token": csrf, "name": "branch-b"}, follow_redirects=False)
    assert group_response.status_code == 303
    profile_response = client.post("/permission-profiles/new", data={
        "csrf_token": csrf, "groupname": "Mikrotik-Read", "attribute": "Mikrotik-Group",
        "op": ":=", "value": "read-only",
    }, follow_redirects=False)
    assert profile_response.status_code == 303

    user_response = client.post("/users/new", data={
        "csrf_token": csrf, "username": "entity-user", "password": "SafePass123",
        "is_active": "1",
    }, follow_redirects=False)
    assert user_response.status_code == 303
    permission_response = client.post("/permissions/new", data={
        "csrf_token": csrf, "username": "entity-user", "devicegroup": "branch-b",
        "permission_level": "Mikrotik-Read",
    }, follow_redirects=False)
    assert permission_response.status_code == 303

    with SessionLocal() as db:
        group = db.query(DeviceGroup).filter_by(name="branch-b").one()
        permission = db.query(NasPermission).filter_by(username="entity-user", devicegroup="branch-b").one()
        profile = db.query(RadGroupReply).filter_by(groupname="Mikrotik-Read", attribute="Mikrotik-Group").one()
        group_id, permission_id, profile_id = group.id, permission.id, profile.id

    updated_permission = client.post(f"/permissions/{permission_id}/edit", data={
        "csrf_token": csrf, "username": "entity-user", "devicegroup": "branch-b",
        "permission_level": "Mikrotik-Read",
    }, follow_redirects=False)
    assert updated_permission.status_code == 303
    profile_delete = client.post(f"/permission-profiles/{profile_id}/delete", data={"csrf_token": csrf}, follow_redirects=False)
    assert profile_delete.status_code == 303

    settings_response = client.post("/settings/edit", data={
        "csrf_token": csrf, "site_name": "Test RADIUS", "default_permission_level": "Mikrotik-Read",
        "session_idle_minutes": "45", "allowed_ips": "", "maintenance_mode": "",
    }, follow_redirects=False)
    assert settings_response.status_code == 303

    with SessionLocal() as db:
        settings = db.query(SiteSettings).filter_by(id=1).one()
        assert settings.site_name == "Test RADIUS"
        assert settings.session_idle_minutes == 45
        assert db.query(NasPermission).filter_by(id=permission_id).count() == 1

    deleted_group = client.post(f"/device-groups/{group_id}/delete", data={"csrf_token": csrf}, follow_redirects=False)
    assert deleted_group.status_code == 303
    with SessionLocal() as db:
        assert db.query(DeviceGroup).filter_by(id=group_id).count() == 0
        assert db.query(NasPermission).filter_by(devicegroup="branch-b").count() == 0


def test_calling_station_crud():
    client, csrf = _login_and_csrf()
    client.post("/users/new", data={"csrf_token": csrf, "username": "station-user", "password": "SafePass123", "is_active": "1"})
    response = client.post("/calling-stations/new", data={
        "csrf_token": csrf, "username": "station-user", "ipaddress": "AA:BB:CC:DD:EE:FF",
    }, follow_redirects=False)
    assert response.status_code == 303
    with SessionLocal() as db:
        from app.models import CallingStationId
        station = db.query(CallingStationId).filter_by(username="station-user").one()
        record_id = station.id
    response = client.post(f"/calling-stations/{record_id}/delete", data={"csrf_token": csrf}, follow_redirects=False)
    assert response.status_code == 303
    with SessionLocal() as db:
        from app.models import CallingStationId
        assert db.query(CallingStationId).filter_by(id=record_id).count() == 0
