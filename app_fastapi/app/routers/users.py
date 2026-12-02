from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import RadUser
from app.schemas import RadUserCreate, RadUserRead, RadUserUpdate
from app.security import require_admin
from app.services.users import UserValidationError, delete_user, save_user, set_user_password

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(require_admin)])


class SetPasswordPayload(BaseModel):
    password: str = Field(min_length=1, max_length=128)


@router.get("", response_model=list[RadUserRead])
def list_users(db: Session = Depends(get_db), limit: int = 50, offset: int = 0):
    limit = min(max(limit, 1), 250)
    offset = max(offset, 0)
    return db.query(RadUser).order_by(RadUser.username).offset(offset).limit(limit).all()


@router.post("", response_model=RadUserRead, status_code=201)
def create_user(payload: RadUserCreate, db: Session = Depends(get_db)):
    try:
        return save_user(
            db,
            username=payload.username,
            password=payload.password,
            is_active=payload.is_active,
            full_name=payload.full_name,
            email=payload.email,
            phone_number=payload.phone_number,
            employee_id=payload.employee_id,
            department=payload.department,
            nas_permissions=payload.nas_permissions,
            calling_station_ids=payload.calling_station_ids,
        )
    except UserValidationError as exc:
        status = 409 if "already exists" in str(exc) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc


@router.get("/{user_id}", response_model=RadUserRead)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.get(RadUser, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="not found")
    return user


@router.patch("/{user_id}", response_model=RadUserRead)
def update_user(user_id: int, payload: RadUserUpdate, db: Session = Depends(get_db)):
    user = db.get(RadUser, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="not found")
    data = payload.model_dump(exclude_unset=True)
    try:
        return save_user(
            db,
            user_id=user_id,
            username=data.get("username", user.username) or user.username,
            password=data.get("password"),
            is_active=data.get("is_active", user.is_active),
            full_name=data.get("full_name", user.full_name) or "",
            email=data.get("email", user.email) or "",
            phone_number=data.get("phone_number", user.phone_number) or "",
            employee_id=data.get("employee_id", user.employee_id) or "",
            department=data.get("department", user.department) or "",
            nas_permissions=data.get("nas_permissions"),
            calling_station_ids=data.get("calling_station_ids"),
        )
    except UserValidationError as exc:
        status = 409 if "already exists" in str(exc) else 422
        raise HTTPException(status_code=status, detail=str(exc)) from exc


@router.post("/{user_id}/set-password", status_code=204)
def change_password(user_id: int, payload: SetPasswordPayload, db: Session = Depends(get_db)):
    try:
        set_user_password(db, user_id, payload.password)
    except UserValidationError as exc:
        raise HTTPException(status_code=404 if "not found" in str(exc) else 422, detail=str(exc)) from exc
    return Response(status_code=204)


@router.delete("/{user_id}", status_code=204)
def remove_user(user_id: int, db: Session = Depends(get_db)):
    try:
        delete_user(db, user_id)
    except UserValidationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(status_code=204)
