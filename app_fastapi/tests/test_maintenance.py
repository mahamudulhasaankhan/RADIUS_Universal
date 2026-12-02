from datetime import datetime, timedelta, timezone

import pytest

from app.database import SessionLocal
from app.maintenance import backfill_nt_passwords, close_stale_sessions
from app.models import RadAcct, RadCheck, RadUser
from app.services.users import save_user
from app.utils import generate_nt_hash


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _accounting_row(radacctid, username, started, updated=None):
    return RadAcct(
        radacctid=radacctid, acctsessionid=f"s-{radacctid}", acctuniqueid=f"u-{radacctid}",
        username=username, nasipaddress="192.0.2.1", acctstarttime=started,
        acctupdatetime=updated, calledstationid="", callingstationid="",
        acctterminatecause="", framedipaddress="", framedipv6address="",
        framedipv6prefix="", framedinterfaceid="", delegatedipv6prefix="",
    )


def test_backfill_dry_run_reports_then_apply_writes_nt_password():
    with SessionLocal() as db:
        save_user(db, username="backfill-user", password="Pass-123", is_active=True)
        db.query(RadCheck).filter(RadCheck.username == "backfill-user").delete()
        db.commit()

    assert backfill_nt_passwords(apply=False) == 1
    with SessionLocal() as db:
        assert db.query(RadCheck).filter(RadCheck.username == "backfill-user").count() == 0

    assert backfill_nt_passwords(apply=True) == 1
    with SessionLocal() as db:
        row = db.query(RadCheck).filter_by(username="backfill-user", attribute="NT-Password").one()
        assert row.value == generate_nt_hash("Pass-123")
        assert backfill_nt_passwords(apply=True) == 0


def test_backfill_repairs_mismatched_and_duplicate_nt_password_rows():
    with SessionLocal() as db:
        user = save_user(db, username="drift-user", password="Pass-123", is_active=True)
        db.query(RadCheck).filter(RadCheck.username == "drift-user").delete()
        db.add_all([
            RadCheck(username="drift-user", attribute="NT-Password", op=":=", value="stale"),
            RadCheck(username="drift-user", attribute="NT-Password", op=":=", value="duplicate"),
        ])
        db.commit()
        assert user.password == generate_nt_hash("Pass-123")

    assert backfill_nt_passwords(apply=True) == 1
    with SessionLocal() as db:
        rows = db.query(RadCheck).filter_by(username="drift-user", attribute="NT-Password").all()
        assert len(rows) == 1
        assert rows[0].value == generate_nt_hash("Pass-123")


def test_close_stale_sessions_dry_run_and_apply():
    now = _utcnow()
    with SessionLocal() as db:
        db.add_all([
            _accounting_row(1, "stale-update", now - timedelta(hours=5), now - timedelta(hours=2)),
            _accounting_row(2, "stale-start", now - timedelta(hours=5)),
            _accounting_row(3, "fresh", now - timedelta(minutes=5), now - timedelta(minutes=1)),
        ])
        db.commit()

    assert close_stale_sessions(30, apply=False) == 2
    with SessionLocal() as db:
        assert db.query(RadAcct).filter(RadAcct.acctstoptime.is_(None)).count() == 3

    assert close_stale_sessions(30, apply=True) == 2
    with SessionLocal() as db:
        closed = {r.username: r for r in db.query(RadAcct).filter(RadAcct.acctstoptime.is_not(None)).all()}
        assert set(closed) == {"stale-update", "stale-start"}
        assert all(r.acctterminatecause == "Stale-Session" for r in closed.values())
        assert closed["stale-update"].acctstoptime == now - timedelta(hours=2)
        assert closed["stale-start"].acctstoptime == now - timedelta(hours=5)
        assert db.query(RadAcct).filter_by(username="fresh").one().acctstoptime is None


def test_close_stale_sessions_rejects_out_of_range_minutes():
    with pytest.raises(ValueError):
        close_stale_sessions(0)
    with pytest.raises(ValueError):
        close_stale_sessions(10081)
