"""SYSTEM HUB API entrypoint.

This first milestone provides the service shell and operational health checks.
Persistence, authentication, project management and execution are added in
separate reviewed milestones rather than exposed as unsafe placeholders.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
import logging
import os

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

APP_ROOT = Path(__file__).resolve().parent
STATIC_DIR = APP_ROOT / "static"
DATA_DIR = Path(os.getenv("SYSTEM_HUB_DATA_DIR", "/data"))

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("system_hub")


@asynccontextmanager
async def lifespan(_: FastAPI):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("SYSTEM HUB starting; persistent data directory: %s", DATA_DIR)
    yield
    logger.info("SYSTEM HUB stopping")


app = FastAPI(
    title="SYSTEM HUB API",
    version="0.1.0",
    description="Platform for managing projects, files and application services.",
    lifespan=lifespan,
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def dashboard() -> HTMLResponse:
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return HTMLResponse(index_file.read_text(encoding="utf-8"))
    return HTMLResponse(
        "<main><h1>SYSTEM HUB</h1><p>Interface is being initialized.</p></main>",
        status_code=200,
    )


@app.get("/health/live", tags=["operations"])
async def liveness() -> dict[str, str]:
    return {"status": "alive", "service": "system-hub"}


@app.get("/health/ready", tags=["operations"])
async def readiness() -> dict[str, str]:
    writable = DATA_DIR.exists() and os.access(DATA_DIR, os.W_OK)
    if not writable:
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail="Persistent storage is not writable")
    return {"status": "ready", "storage": "writable"}


@app.get("/api/v1/system", tags=["system"])
async def system_info() -> dict[str, str]:
    return {
        "name": "SYSTEM HUB",
        "version": app.version,
        "environment": os.getenv("RAILWAY_ENVIRONMENT_NAME", "local"),
        "status": "operational",
    }
