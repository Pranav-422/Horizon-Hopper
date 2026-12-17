"""Horizon Hopper — FastAPI application entry point."""

import logging
import os
import sys
from contextlib import asynccontextmanager

# Ensure the backend directory is on sys.path so `app.*` imports work
# regardless of the working directory used to launch the server.
_BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from dotenv import load_dotenv

load_dotenv(os.path.join(_BACKEND_DIR, ".env"))

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import settings
from app.db.database import init_db

# ── Structured logging ────────────────────────────────────────

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("horizon_hopper")

settings.validate_for_runtime()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not settings.STATELESS:
        init_db()
    logger.info("Horizon Hopper started (env=%s)", settings.ENV)
    yield


# ── App ───────────────────────────────────────────────────────

app = FastAPI(
    title="Horizon Hopper API",
    description="Personalized Agentic Travel Planner for Tamil Nadu",
    version="3.1.0",
    lifespan=lifespan,
    # Interactive docs only outside production.
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

# The frontend and API share an origin by default.
# CORS only matters for direct calls, so keep it to known origins.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cache-Control", "no-store")
    return response


# ── Global error handler ─────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch unhandled exceptions and return a clean JSON error."""
    logger.error(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url.path,
        exc,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.DEBUG and not settings.is_production else "Something went wrong",
        },
    )


app.include_router(router)


@app.get("/api/health")
@app.get("/")
def health():
    return {"status": "ok", "service": "horizon-hopper-backend", "version": "3.1.0"}


@app.get("/healthz")
def healthz():
    """Readiness probe: verifies the database is reachable."""
    if settings.STATELESS:
        return {"status": "ok"}
    from app.db.database import get_db

    try:
        with get_db() as conn:
            conn.execute("SELECT 1").fetchone()
    except Exception:
        logger.exception("Health check failed")
        return JSONResponse(status_code=503, content={"status": "unhealthy"})
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=not settings.is_production)
