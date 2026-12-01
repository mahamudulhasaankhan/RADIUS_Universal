from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RadAcct
from app.security import require_admin

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[Depends(require_admin)])


@router.get("/top-users")
def top_users(limit: int = 10, db: Session = Depends(get_db)):
    rows = (
        db.query(
            RadAcct.username,
            func.coalesce(func.sum(RadAcct.acctinputoctets), 0).label("in_bytes"),
            func.coalesce(func.sum(RadAcct.acctoutputoctets), 0).label("out_bytes"),
            func.count(RadAcct.radacctid).label("sessions"),
        )
        .group_by(RadAcct.username)
        .order_by(func.sum(RadAcct.acctinputoctets + RadAcct.acctoutputoctets).desc())
        .limit(limit)
        .all()
    )
    return [
        {"username": r.username, "in_bytes": int(r.in_bytes), "out_bytes": int(r.out_bytes), "sessions": int(r.sessions)}
        for r in rows
    ]