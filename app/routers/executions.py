from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db
from app.dependencies import current_user, project_access
from app.models import ExecutionJob, User
from app.schemas import ExecutionRequest

router = APIRouter(prefix="/api/v1/projects/{project_id}/executions", tags=["isolated execution"])

@router.get("/capabilities")
def capabilities():
    return {
        "enabled": False,
        "provider_configured": bool(settings.sandbox_api_url and settings.sandbox_api_token),
        "policy": "deny-by-default",
        "message": "Execução permanece bloqueada até configurar e validar um provedor de sandbox isolado."
    }

@router.post("", status_code=503)
def request_execution(project_id: int, data: ExecutionRequest, db: Session = Depends(get_db), user: User = Depends(current_user)):
    project_access(project_id, user, db)
    # Railway application containers are not treated as a security boundary for arbitrary user code.
    # No shell/subprocess fallback is permitted. A dedicated sandbox provider must be integrated and verified first.
    raise HTTPException(503, detail="Executor desativado por segurança: provedor de sandbox isolado ainda não configurado.")
