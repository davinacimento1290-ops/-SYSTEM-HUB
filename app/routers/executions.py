from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies import current_user, project_access
from app.models import User
from app.schemas import ExecutionRequest

router = APIRouter(prefix="/api/v1/projects/{project_id}/executions", tags=["isolated execution"])

@router.get("/capabilities")
def capabilities(project_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_access(project_id, user, db)
    return {
        "enabled": False,
        "provider_integrated": False,
        "policy": "deny-by-default",
        "message": "Execução bloqueada: nenhum provedor de sandbox isolado foi integrado e validado."
    }

@router.post("", status_code=503)
def request_execution(project_id: int, data: ExecutionRequest, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_access(project_id, user, db)
    # Never run user code in the API process or fall back to a local shell.
    raise HTTPException(503, detail="Executor desativado por segurança. Integre e valide um provedor de sandbox isolado antes de habilitar execuções.")
