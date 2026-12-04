"""Klinexa API entry point."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .agents import REGISTRY
from .agents.llm import LLMClient
from .config import settings
from .routers import (
    agents,
    analytics,
    appointments,
    auth,
    billing,
    compliance,
    crm,
    encounters,
    labs,
    patients,
    pharmacy,
    staff,
)
from .seed import init_db


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Klinexa API",
    version=settings.VERSION,
    description="AI-powered medical ERP & CRM: EHR, scheduling, labs, pharmacy, billing, CRM, compliance and AI agents.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


for module in (auth, staff, patients, appointments, encounters, labs, pharmacy, billing, crm, analytics, compliance, agents):
    app.include_router(module.router)


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.VERSION,
            "ai_provider": LLMClient().label, "agents": len(REGISTRY)}


# Serve the built React app (single-container deployment)
_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if _dist.exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            from fastapi import HTTPException

            raise HTTPException(404, "Not found")
        target = _dist / path
        if path and target.is_file() and _dist in target.resolve().parents:
            return FileResponse(target)
        return FileResponse(_dist / "index.html")
