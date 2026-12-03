import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import RedirectResponse

from app.api import router
from app.config import settings
from app.database import engine
from app.live_camera import live_cameras
from app.middleware import RequestLimiter
from app import models  # noqa: F401


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    workspace = Path(__file__).resolve().parents[2]
    (workspace / settings.upload_dir).resolve().mkdir(parents=True, exist_ok=True)
    (workspace / settings.evidence_dir).resolve().mkdir(parents=True, exist_ok=True)
    try:
        yield
    finally:
        live_cameras.stop_all()


app = FastAPI(title=settings.app_name, description="Human-reviewed campus safety alert and response platform.", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_origin], allow_credentials=True, allow_methods=["*"], allow_headers=["Authorization", "Content-Type"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
app.middleware("http")(RequestLimiter())


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


app.include_router(router)


@app.get("/health")
def health():
    return {"status": "ok", "service": settings.app_name}


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")
