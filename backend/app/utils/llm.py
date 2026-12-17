"""Shared Groq client — one instance, with a request timeout."""

from functools import lru_cache

from app.core.config import settings

try:
    from groq import Groq
except Exception:  # pragma: no cover - optional dependency at runtime
    Groq = None


@lru_cache(maxsize=1)
def get_llm_client():
    """Return a Groq client, or None when no key/library is available."""
    if not settings.GROQ_API_KEY or Groq is None:
        return None
    return Groq(
        api_key=settings.GROQ_API_KEY,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=0,
    )
