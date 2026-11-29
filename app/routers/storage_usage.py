from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import current_user
from app.models import User
from app.quota import account_storage_usage

router = APIRouter(prefix="/api/v1/account", tags=["storage"])

@router.get("/storage")
def storage_usage(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return account_storage_usage(db, user.id)
