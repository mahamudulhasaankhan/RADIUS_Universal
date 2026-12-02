from app.database import SessionLocal
from app.models import (
    CallingStationId, DeviceGroup, NasPermission, RadCheck, RadReply,
    RadUser, RadUserGroup,
)
from app.services.users import delete_user, save_user, set_user_password
from app.utils import generate_nt_hash


def test_user_create_and_password_sync_to_radcheck():
    with SessionLocal() as db:
        db.add(DeviceGroup(name="edge"))
        db.commit()
        user = save_user(
            db,
            username="alice",
            password="Pass-123",
            is_active=True,
            nas_permissions=["edge"],
            calling_station_ids=["AA:BB:CC:DD:EE:FF"],
        )
        check = db.query(RadCheck).filter_by(username="alice", attribute="NT-Password").one()
        assert check.value == generate_nt_hash("Pass-123")
        assert check.value != "Pass-123"
        assert db.query(NasPermission).filter_by(username="alice", devicegroup="edge").count() == 1
        assert db.query(CallingStationId).filter_by(username="alice").count() == 1
        set_user_password(db, user.id, "New-Pass-456")
        assert check.value == generate_nt_hash("New-Pass-456")


def test_user_rename_moves_radcheck_and_related_rows():
    with SessionLocal() as db:
        db.add(DeviceGroup(name="core"))
        db.commit()
        user = save_user(
            db, username="before", password="Pass-123", is_active=True,
            nas_permissions=["core"], calling_station_ids=["station-1"],
        )
        db.add(RadReply(username="before", attribute="Session-Timeout", op=":=", value="3600"))
        db.add(RadUserGroup(username="before", groupname="staff", priority=1))
        db.commit()
        save_user(
            db, user_id=user.id, username="after", password=None, is_active=True,
            full_name="", email="", phone_number="", employee_id="", department="",
            nas_permissions=["core"], calling_station_ids=["station-1"],
        )
        assert db.query(RadCheck).filter_by(username="before").count() == 0
        assert db.query(RadCheck).filter_by(username="after", attribute="NT-Password").count() == 1
        assert db.query(RadReply).filter_by(username="after").count() == 1
        assert db.query(RadUserGroup).filter_by(username="after").count() == 1
        assert db.query(NasPermission).filter_by(username="after").count() == 1
        assert db.query(CallingStationId).filter_by(username="after").count() == 1


def test_user_delete_removes_auth_and_policy_rows_but_not_accounting():
    with SessionLocal() as db:
        db.add(DeviceGroup(name="access"))
        db.commit()
        user = save_user(db, username="remove-me", password="Pass-123", is_active=True,
                         nas_permissions=["access"], calling_station_ids=["station-2"])
        db.add(RadReply(username="remove-me", attribute="Session-Timeout", op=":=", value="60"))
        db.add(RadUserGroup(username="remove-me", groupname="staff", priority=1))
        db.commit()
        delete_user(db, user.id)
        assert db.query(RadUser).filter_by(username="remove-me").count() == 0
        assert db.query(RadCheck).filter_by(username="remove-me").count() == 0
        assert db.query(RadReply).filter_by(username="remove-me").count() == 0
        assert db.query(RadUserGroup).filter_by(username="remove-me").count() == 0
        assert db.query(NasPermission).filter_by(username="remove-me").count() == 0
        assert db.query(CallingStationId).filter_by(username="remove-me").count() == 0
