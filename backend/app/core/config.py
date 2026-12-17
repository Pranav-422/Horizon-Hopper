"""Centralized application settings — loaded from .env + environment."""

import os
import secrets
from pathlib import Path

from pydantic_settings import BaseSettings

_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
_VERCEL = os.getenv("VERCEL") == "1"


class Settings(BaseSettings):
    # ── Environment ──
    # "development" or "production". Production refuses insecure defaults.
    ENV: str = "production" if _VERCEL else "development"
    STATELESS: bool = _VERCEL

    # ── Paths ──
    BASE_DIR: Path = _BACKEND_DIR
    DATA_DIR: Path = BASE_DIR / "data"
    DB_PATH: Path = BASE_DIR / "horizon_hopper.db"

    # ── LLM ──
    GROQ_API_KEY: str = ""
    LLM_MODEL: str = "llama-3.3-70b-versatile"
    LLM_TIMEOUT_SECONDS: float = 8.0

    # ── JWT Auth ──
    JWT_SECRET: str = ""
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24

    # ── HTTP ──
    # Comma-separated list of allowed browser origins.
    CORS_ORIGINS: str = ""
    # Requests per minute per client IP.
    RATE_LIMIT_LOGIN_PER_MIN: int = 10
    RATE_LIMIT_PLAN_PER_MIN: int = 10

    # ── App ──
    APP_NAME: str = "Horizon Hopper"
    DEBUG: bool = False

    INTENT_LABELS: list[str] = [
        "office_commute", "business_trip", "job_interview", "leisure_trip"
    ]

    model_config = {"env_file": str(_BACKEND_DIR / ".env"), "extra": "ignore"}

    @property
    def is_production(self) -> bool:
        return _VERCEL or self.ENV.lower() == "production"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def validate_for_runtime(self) -> None:
        """Fail fast on insecure configuration in production."""
        if not self.JWT_SECRET and not self.is_production and not self.STATELESS:
            self.JWT_SECRET = secrets.token_urlsafe(48)
        if len(self.JWT_SECRET.strip()) < 32 or self.JWT_SECRET in {
            "dev-only-insecure-secret-change-me", "horizon-hopper-" + "secret-change-in-prod"
        }:
            raise RuntimeError("Set JWT_SECRET to a private random value of at least 32 characters")
        if "*" in self.cors_origins:
            raise RuntimeError("CORS_ORIGINS requires explicit origins")
        if _VERCEL and not self.STATELESS:
            raise RuntimeError("Vercel requires stateless sessions")
        if self.is_production and min(self.RATE_LIMIT_LOGIN_PER_MIN, self.RATE_LIMIT_PLAN_PER_MIN) < 1:
            raise RuntimeError("Set positive production rate limits")


settings = Settings()

# ── Backward-compatible module-level exports ──────────────────
# Existing agents import these directly:
#   from app.core.config import GROQ_API_KEY, MODEL, INTENT_LABELS
GROQ_API_KEY = settings.GROQ_API_KEY
MODEL = settings.LLM_MODEL
INTENT_LABELS = settings.INTENT_LABELS
CHENNAI_AREAS = [
    "Tambaram", "Velachery", "OMR", "Guindy", "Tidel Park",
    "Siruseri", "Mahabalipuram", "T. Nagar", "Egmore", "Anna Nagar",
    "Adyar", "Perungudi", "Sholinganallur", "Chrompet", "Pallavaram",
]
