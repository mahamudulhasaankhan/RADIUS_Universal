import hmac

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RadCheck, RadUser
from app.security import require_admin
from app.utils import generate_nt_hash

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(require_admin)])


class VerifyRequest(BaseModel):
    username: str
    password: str


class VerifyResponse(BaseModel):
    ok: bool
    reason: str | None = None


@router.post("/verify", response_model=VerifyResponse)
def verify_credentials(payload: VerifyRequest, db: Session = Depends(get_db)):
    managed = db.query(RadUser).filter(RadUser.username == payload.username).first()
    if managed is not None and not managed.is_active:
        return VerifyResponse(ok=False, reason="account disabled")

    nt = (
        db.query(RadCheck)
        .filter(RadCheck.username == payload.username, RadCheck.attribute == "NT-Password")
        .first()
    )
    if nt is not None:
        return VerifyResponse(ok=hmac.compare_digest(nt.value.upper(), generate_nt_hash(payload.password)))

    # Unmanaged FreeRADIUS users can still use the standard cleartext check row.
    if managed is None:
        cleartext = (
            db.query(RadCheck)
            .filter(RadCheck.username == payload.username, RadCheck.attribute == "Cleartext-Password")
            .first()
        )
        if cleartext is not None:
            return VerifyResponse(ok=hmac.compare_digest(cleartext.value, payload.password))
    return VerifyResponse(ok=False, reason="credential not found")
