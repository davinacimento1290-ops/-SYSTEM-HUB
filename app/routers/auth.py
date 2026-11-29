from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.dependencies import current_user
from app.models import User
from app.schemas import UserCreate, UserPublic, TokenResponse
from app.security import hash_password, verify_password, create_access_token

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])

class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)

@router.post("/register", response_model=UserPublic, status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    email, username = data.email.lower(), data.username.strip()
    if db.query(User).filter(or_(func.lower(User.email) == email, func.lower(User.username) == username.lower())).first():
        raise HTTPException(status_code=409, detail="E-mail ou usuário já cadastrado")
    # Bootstrap the first account as the initial administrator.
    role = "admin" if db.query(User).count() == 0 else "user"
    user = User(email=email, username=username, password_hash=hash_password(data.password), role=role)
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="E-mail ou usuário já cadastrado")
    return user

@router.post("/login", response_model=TokenResponse)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    identity = form.username.strip().lower()
    user = db.query(User).filter(or_(func.lower(User.email) == identity, func.lower(User.username) == identity)).first()
    if not user or not user.is_active or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciais inválidas", headers={"WWW-Authenticate": "Bearer"})
    return TokenResponse(access_token=create_access_token(user.id, user.role), expires_in=settings.access_token_minutes * 60)

@router.get("/me", response_model=UserPublic)
def me(user: User = Depends(current_user)):
    return user

@router.post("/change-password", status_code=204)
def change_password(data: PasswordChange, db: Session = Depends(get_db), user: User = Depends(current_user)):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Senha atual incorreta")
    user.password_hash = hash_password(data.new_password)
    db.commit()
