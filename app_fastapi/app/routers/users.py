from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RadUser
from app.schemas import RadUserCreate, RadUserRead
from app.utils import generate_nt_hash
from app.security import require_admin

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(require_admin)])


class SetPasswordPayload(BaseModel):
    password: str


@router.get("", response_model=list[RadUserRead])
def list_users(db: Session = Depends(get_db), limit: int = 50, offset: int = 0):
    return db.query(RadUser).offset(offset).limit(limit).all()


@router.post("", response_model=RadUserRead, status_code=201)
def create_user(payload: RadUserCreate, db: Session = Depends(get_db)):
    if db.query(RadUser).filter(RadUser.username == payload.username).first():
        raise HTTPException(status_code=409, detail="username already exists")
    user = RadUser(
        username=payload.username,
        password=generate_nt_hash(payload.password),
        is_active=payload.is_active,
        full_name=payload.full_name,
        email=payload.email,
        phone_number=payload.phone_number,
        employee_id=payload.employee_id,
        department=payload.department,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/{user_id}", response_model=RadUserRead)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(RadUser, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="not found")
    return user


@router.post("/{user_id}/set-password", status_code=204)
def set_password(user_id: int, payload: SetPasswordPayload, db: Session = Depends(get_db)):
    user = db.get(RadUser, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="not found")
    user.password = generate_nt_hash(payload.password)
    db.commit()