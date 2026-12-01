from fastapi import APIRouter

from app.database import SessionLocal

router = APIRouter(tags=["health"])


@router.get("/healthz")
def healthz():
    try:
        with SessionLocal() as db:
            db.execute(__import__("sqlalchemy").text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "checks": {"database": "ok" if db_ok else "error"}}