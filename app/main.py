from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles


DATA_DIR = Path(os.getenv("SYSTEM_HUB_DATA_DIR", "/data"))
STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(
    title="SYSTEM HUB API",
    version="0.1.0",
    description="Initial service foundation for SYSTEM HUB.",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/health/live", tags=["health"])
async def live() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/health/ready", tags=["health"])
async def ready() -> dict[str, str]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return {"status": "ready", "storage": "available"}


@app.get("/api/v1/system", tags=["system"])
async def system_info() -> dict[str, str]:
    return {
        "name": "SYSTEM HUB",
        "version": app.version,
        "stage": "foundation",
        "status": "operational",
    }


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def dashboard() -> HTMLResponse:
    page = STATIC_DIR / "index.html"
    return HTMLResponse(page.read_text(encoding="utf-8"))
