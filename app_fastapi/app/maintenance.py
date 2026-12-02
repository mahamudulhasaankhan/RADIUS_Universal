"""Safe maintenance operations for FastAPI-managed RADIUS records."""
import argparse
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, func, or_, update

from app.database import SessionLocal
from app.models import RadAcct, RadCheck, RadUser
from app.services.users import _sync_nt_password


def backfill_nt_passwords(apply: bool = False) -> int:
    with SessionLocal() as db:
        users = db.query(RadUser).order_by(RadUser.id).all()
        needs_sync = []
        for user in users:
            rows = db.query(RadCheck).filter(
                RadCheck.username == user.username,
                RadCheck.attribute == "NT-Password",
            ).order_by(RadCheck.id).all()
            if len(rows) != 1 or rows[0].value != user.password:
                needs_sync.append(user)
        if apply:
            for user in needs_sync:
                _sync_nt_password(db, user.username, user.password)
            db.commit()
        return len(needs_sync)


def close_stale_sessions(minutes: int, apply: bool = False) -> int:
    if minutes < 1 or minutes > 10080:
        raise ValueError("minutes must be between 1 and 10080")
    # RADIUS tables store naive UTC timestamps; build the cutoff the same way.
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=minutes)
    stale = and_(
        RadAcct.acctstoptime.is_(None),
        or_(
            and_(RadAcct.acctupdatetime.is_not(None), RadAcct.acctupdatetime < cutoff),
            and_(RadAcct.acctupdatetime.is_(None), RadAcct.acctstarttime < cutoff),
        ),
    )
    with SessionLocal() as db:
        if not apply:
            return int(db.query(RadAcct).filter(stale).count())
        result = db.execute(
            update(RadAcct)
            .where(stale)
            .values(
                acctstoptime=func.coalesce(RadAcct.acctupdatetime, RadAcct.acctstarttime),
                acctterminatecause="Stale-Session",
            )
        )
        db.commit()
        return result.rowcount


def main():
    parser = argparse.ArgumentParser(description="RADIUS Manager maintenance commands")
    sub = parser.add_subparsers(dest="command", required=True)
    backfill = sub.add_parser("backfill-radcheck", help="Sync existing managed NT hashes to FreeRADIUS")
    backfill.add_argument("--apply", action="store_true", help="Write missing NT-Password rows (default is dry-run)")
    stale = sub.add_parser("close-stale-sessions", help="Close sessions silent beyond the configured interval")
    stale.add_argument("--minutes", type=int, default=30)
    stale.add_argument("--apply", action="store_true", help="Apply changes; default is dry-run")
    args = parser.parse_args()

    if args.command == "backfill-radcheck":
        count = backfill_nt_passwords(apply=args.apply)
        print(f"managed_users_missing_nt_password={count} mode={'apply' if args.apply else 'dry-run'}")
    elif args.command == "close-stale-sessions":
        count = close_stale_sessions(args.minutes, apply=args.apply)
        print(f"stale_sessions={count} minutes={args.minutes} mode={'apply' if args.apply else 'dry-run'}")


if __name__ == "__main__":
    main()
