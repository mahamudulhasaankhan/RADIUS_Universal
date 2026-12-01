from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RadUser
from app.schemas import RadUserCreate, RadUserRead

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[RadUserRead])
def list_users(db: Session = Depends(get_db), limit: int = 50, offset: int = 0):
    return db.query(RadUser).offset(offset).limit(limit).all()


@router.post("", response_model=RadUserRead, status_code=201)
def create_user(payload: RadUserCreate, db: Session = Depends(get_db)):
    if db.query(RadUser).filter(RadUser.username == payload.username).first():
        raise HTTPException(status_code=409, detail="username already exists")
    # NOTE: NT-hash generation should reuse the Django helper in production.
    user = RadUser(username=payload.username, password=payload.password.upper(), is_active=payload.is_active, device_group=payload.device_group)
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