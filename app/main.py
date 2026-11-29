from __future__ import annotations
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from app.config import settings
from app.database import engine
from app.routers import auth, projects, files, backups, executions, storage_usage
from app.storage import storage

STATIC_DIR = Path(__file__).parent / "static"

@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.environment.lower() == "production":
        if len(settings.jwt_secret) < 32 or settings.jwt_secret.startswith("CHANGE-ME"):
            raise RuntimeError("JWT_SECRET forte é obrigatório em produção")
        if settings.storage_backend.lower() != "s3":
            raise RuntimeError("Armazenamento S3 persistente é obrigatório em produção")
        if settings.sqlalchemy_url.startswith("sqlite"):
            raise RuntimeError("PostgreSQL é obrigatório em produção")
    yield

app = FastAPI(
    title="SYSTEM HUB API",
    version="0.2.0",
    description="Gestão de contas, projetos, arquivos, backups e controle seguro de execução.",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(files.router)
app.include_router(backups.router)
app.include_router(executions.router)\napp.include_router(storage_usage.router)

@app.get("/health/live", tags=["health"])
def live():
    return {"status": "alive", "version": app.version}

@app.get("/health/ready", tags=["health"])
def ready():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        storage.check()
        return {"status": "ready", "database": "available", "storage": "available", "storage_backend": settings.storage_backend}
    except Exception:
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail="Dependência indisponível")

@app.get("/api/v1/system", tags=["system"])
def system_info():
    return {
        "name": settings.app_name,
        "version": app.version,
        "environment": settings.environment,
        "modules": {
            "authentication": "active",
            "postgresql": "configured_by_DATABASE_URL",
            "projects": "active",
            "files": "active",
            "file_versions": "active",
            "backups": "active",
            "isolated_execution": "disabled_until_sandbox_provider_validation",
        },
    }

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard():
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))
