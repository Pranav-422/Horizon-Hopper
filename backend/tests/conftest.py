"""Test setup: isolated temp database, offline LLM, seeded demo users.

Environment must be configured before any `app.*` import, which is why it
happens at module import time here (pytest loads conftest first).
"""

import os
import sys
import tempfile

_TMP = tempfile.mkdtemp(prefix="hh-tests-")
os.environ["DB_PATH"] = os.path.join(_TMP, "test.db")
os.environ["GROQ_API_KEY"] = ""  # deterministic, offline fallbacks
os.environ["ENV"] = "development"
os.environ["DEMO_MODE"] = "true"
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 32
os.environ["RATE_LIMIT_LOGIN_PER_MIN"] = "1000"
os.environ["RATE_LIMIT_PLAN_PER_MIN"] = "1000"

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from scripts.seed_demo_users import seed  # noqa: E402

seed()
