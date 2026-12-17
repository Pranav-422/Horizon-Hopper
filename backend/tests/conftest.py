"""Isolate all tests from local accounts, credentials and network services."""
import os
import tempfile
from pathlib import Path
import pytest

_tmp = tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=str(Path(_tmp.name) / "test.db"), BASE_DIR=_tmp.name,
                  ENV="test", VERCEL="0", GROQ_API_KEY="", STATELESS="false", JWT_SECRET=os.urandom(32).hex())

@pytest.fixture(scope="session", autouse=True)
def seed():
    from app.db.database import init_db, get_db, save_user_memory, add_trip
    init_db()
    from app.core.security import hash_password
    for uid, name, mode in [("arjun", "Arjun Sharma", "Metro"), ("priya", "Priya Nair", "Cab"), ("vikram", "Vikram", "Train")]:
        with get_db() as db:
            db.execute("INSERT INTO users(id,name,avatar,password_hash) VALUES (?,?,?,?)",
                       (uid, name, "🧑‍💼", hash_password("fixture-"+uid)))
        save_user_memory(uid, {"preferred_transport":mode,"food_preference":"Vegetarian"})
        add_trip(uid,"leisure_trip","Example trip")

@pytest.fixture(autouse=True)
def offline(monkeypatch):
    from app.core.security import login_limiter, plan_limiter
    login_limiter.reset()
    plan_limiter.reset()
    monkeypatch.setattr("app.agents.attraction_agent.fetch_wikipedia_nearby",lambda *a, **kw: [])
