"""JWT token creation & verification, password hashing, auth dependencies, rate limiting."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import HTTPException, Request

from app.core.config import settings


# ── Password hashing ─────────────────────────────────────────

# bcrypt only uses the first 72 bytes; reject longer inputs explicitly.
MAX_PASSWORD_BYTES = 72


def hash_password(plain: str) -> str:
    """Return a bcrypt hash of the plain-text password."""
    return bcrypt.hashpw(plain.encode()[:MAX_PASSWORD_BYTES], bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """Check a plain-text password against its bcrypt hash."""
    encoded = plain.encode()
    if len(encoded) > MAX_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(encoded, hashed.encode())
    except (ValueError, TypeError):
        # Malformed hash — never fall back to plain-text comparison.
        return False


# ── JWT tokens ────────────────────────────────────────────────


def create_token(user_id: str, extra: dict | None = None) -> str:
    """Create a signed JWT for the given user."""
    now = datetime.now(timezone.utc)
    payload = {
        **(extra or {}),
        "sub": user_id,
        "iat": now,
        "exp": now + timedelta(hours=settings.JWT_EXPIRE_HOURS),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict | None:
    """Decode and verify a JWT. Returns the payload dict or None."""
    try:
        return jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        return None


# ── FastAPI auth dependencies ────────────────────────────────


def optional_user(request: Request) -> str | None:
    """Return the user_id from a valid Bearer token, or None for guests."""
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    payload = decode_token(auth[7:].strip())
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    return payload["sub"]


def require_user(request: Request) -> str:
    """Return the authenticated user_id or raise 401."""
    user_id = optional_user(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user_id


def require_same_user(user_id: str, request: Request) -> str:
    """Ensure the path user_id matches the authenticated user."""
    current = require_user(request)
    if current != user_id.lower():
        raise HTTPException(status_code=403, detail="Not allowed to access another user's data")
    return current


# ── Rate limiting ─────────────────────────────────────────────


class RateLimiter:
    """Sliding-window, in-process rate limiter keyed by client IP.

    Per-process only: with several workers/instances put a shared limiter
    (Redis, API gateway, or reverse proxy) in front as well.
    """

    def __init__(self, limit: int, window_seconds: float = 60.0):
        self.limit = limit
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def __call__(self, request: Request) -> None:
        if self.limit <= 0:
            return
        key = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                retry = int(self.window - (now - hits[0])) + 1
                raise HTTPException(
                    status_code=429,
                    detail="Too many requests, slow down",
                    headers={"Retry-After": str(retry)},
                )
            hits.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


login_limiter = RateLimiter(settings.RATE_LIMIT_LOGIN_PER_MIN)
plan_limiter = RateLimiter(settings.RATE_LIMIT_PLAN_PER_MIN)
