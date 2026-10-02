"""Centralized application settings — loaded from .env + environment."""

import logging
from pathlib import Path

from pydantic_settings import BaseSettings

_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
_DEFAULT_JWT_SECRET = "dev-only-insecure-secret-change-me"

logger = logging.getLogger("horizon_hopper")


class Settings(BaseSettings):
    # ── Environment ──
    # "development" or "production". Production refuses insecure defaults.
    ENV: str = "development"

    # ── Paths ──
    BASE_DIR: Path = _BACKEND_DIR
    DATA_DIR: Path = BASE_DIR / "data"
    DB_PATH: Path = BASE_DIR / "horizon_hopper.db"

    # ── LLM ──
    GROQ_API_KEY: str = ""
    LLM_MODEL: str = "llama-3.3-70b-versatile"
    LLM_TIMEOUT_SECONDS: float = 20.0

    # ── JWT Auth ──
    JWT_SECRET: str = _DEFAULT_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_HOURS: int = 24

    # ── HTTP ──
    # Comma-separated list of allowed browser origins.
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Requests per minute per client IP.
    RATE_LIMIT_LOGIN_PER_MIN: int = 10
    RATE_LIMIT_PLAN_PER_MIN: int = 10

    # ── App ──
    APP_NAME: str = "Horizon Hopper"
    DEBUG: bool = False
    # Exposes the demo-profile picker (/api/users) on the login screen.
    DEMO_MODE: bool = True

    INTENT_LABELS: list[str] = [
        "office_commute", "business_trip", "job_interview", "leisure_trip"
    ]

    model_config = {"env_file": str(_BACKEND_DIR / ".env"), "extra": "ignore"}

    @property
    def is_production(self) -> bool:
        return self.ENV.lower() == "production"

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def validate_for_runtime(self) -> None:
        """Fail fast on insecure configuration in production."""
        if not self.is_production:
            if self.JWT_SECRET == _DEFAULT_JWT_SECRET:
                logger.warning("JWT_SECRET is the insecure dev default; set it before deploying.")
            return
        problems = []
        if self.JWT_SECRET == _DEFAULT_JWT_SECRET or len(self.JWT_SECRET) < 32:
            problems.append("JWT_SECRET must be set to a random value of at least 32 characters")
        if "*" in self.cors_origins:
            problems.append("CORS_ORIGINS must list explicit origins, not '*'")
        if problems:
            raise RuntimeError("Invalid production configuration: " + "; ".join(problems))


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
