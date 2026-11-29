from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import User
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    payload = decode_access_token(token)
    try:
        user_id = int(payload["sub"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(status_code=401, detail="Sessão inválida")
    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Conta indisponível")
    return user

def project_access(project_id: int, user: User, db: Session):
    from app.models import Project
    project = db.get(Project, project_id)
    if not project or (project.owner_id != user.id and user.role != "admin"):
        raise HTTPException(status_code=404, detail="Projeto não encontrado")
    return project
