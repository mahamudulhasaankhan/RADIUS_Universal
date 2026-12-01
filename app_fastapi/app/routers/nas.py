from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Nas
from app.schemas import NasRead
from app.security import require_admin

router = APIRouter(prefix="/nas", tags=["nas"], dependencies=[Depends(require_admin)])


@router.get("", response_model=list[NasRead])
def list_nas(db: Session = Depends(get_db), limit: int = 50, offset: int = 0):
    return db.query(Nas).offset(offset).limit(limit).all()