from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RadCheck, RadUser
from app.utils import generate_nt_hash
from app.security import require_admin

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(require_admin)])


class VerifyRequest(BaseModel):
    username: str
    password: str


class VerifyResponse(BaseModel):
    ok: bool
    reason: str | None = None


@router.post("/verify", response_model=VerifyResponse)
def verify_credentials(payload: VerifyRequest, db: Session = Depends(get_db)):
    # Prefer NT-Password check (Windows clients)
    nt = (
        db.query(RadCheck)
        .filter(RadCheck.username == payload.username, RadCheck.attribute == "NT-Password")
        .first()
    )
    if nt is not None:
        return VerifyResponse(ok=nt.value == generate_nt_hash(payload.password))
    # Fallback: Cleartext-Password
    cp = (
        db.query(RadCheck)
        .filter(RadCheck.username == payload.username, RadCheck.attribute == "Cleartext-Password")
        .first()
    )
    if cp is not None:
        return VerifyResponse(ok=cp.value == payload.password)
    # Management user record: NT hash is stored in the `radusers` table.
    ru = db.query(RadUser).filter(RadUser.username == payload.username).first()
    if ru is not None:
        return VerifyResponse(ok=ru.password == generate_nt_hash(payload.password))
    return VerifyResponse(ok=False, reason="user not found")