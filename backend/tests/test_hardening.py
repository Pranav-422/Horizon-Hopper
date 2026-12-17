"""Regression tests for the merged guest and database-backed paths."""
import pytest
from fastapi.testclient import TestClient

from main import app
from app.core.config import settings, Settings
from app.core.security import create_token, login_limiter, plan_limiter, verify_password
from app.db.database import get_user, get_user_memory

client = TestClient(app)
trip = {"source": "Chennai", "destination": "Madurai", "purpose": "Leisure"}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def guest():
    return bearer(client.post("/api/auth/demo", json={}).json()["token"])


def test_account_identity_and_deleted_account():
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=bearer(create_token("absent"))).status_code == 401
    profile = client.get("/api/auth/me", headers=bearer(create_token("arjun"))).json()
    assert set(profile) == {"id", "name", "avatar", "memory"}
    assert profile["id"] == "arjun"


def test_token_integrity_and_legacy_hashes():
    token = create_token("arjun")
    head, claims, signature = token.split(".")
    invalid = "X" if signature[0] != "X" else "Y"
    for value in ("garbage", ".".join([head, claims, invalid + signature[1:]])):
        assert client.post("/api/trips/plan", json=trip, headers=bearer(value)).status_code == 401
    assert not verify_password("example", "example")
    assert not verify_password("x" * 73, "invalid")


def test_stateless_guest_roundtrip(monkeypatch):
    monkeypatch.setattr(settings, "STATELESS", True)
    with TestClient(app) as api:
        assert api.get("/healthz").status_code == 200
        assert api.get("/api/health").json()["version"] == "3.1.0"
        hdr = guest()
        me = api.get("/api/auth/me", headers=hdr).json()
        assert me["id"].startswith("demo-")
        assert api.post("/api/auth/login", json={"username":"u", "password":"p"}).status_code == 403
        assert api.get("/api/auth/me", headers=bearer(create_token("arjun"))).status_code == 401
        local = f"/api/users/{me['id']}/memory"
        update = api.patch(local, json={"food_preference":"Vegan"}, headers=hdr).json()
        for i in range(6):
            update = api.post("/api/trips/plan", json=trip, headers=bearer(update["token"])).json()
            assert update["memory"]["trip_count"] == i+1
        assert len(update["memory"]["past_trips"]) == 5
        assert update["memory"]["food_preference"] == "Vegan"
        assert api.patch(local, json={}, headers=guest()).status_code == 403
    monkeypatch.setattr(settings, "STATELESS", False)
    assert get_user(me["id"]) is None


def test_known_route_and_train():
    data = client.post("/api/trips/plan", json=trip, headers=guest()).json()
    assert 400 < data["location_info"]["approximate_distance_km"] < 600
    assert 360 < data["location_info"]["estimated_drive_time_mins"] < 660
    train = next(x for x in data["sections"]["commute"]["items"] if x["mode"].startswith("Train"))
    assert train["duration"] == "510 min"
    assert all("₹" not in x["price"] for x in data["sections"]["stay"])
    assert any(x["best_time"] for x in data["sections"]["attractions"])
    assert all("|" not in x["name"] for x in data["sections"]["attractions"])


def test_city_aliases():
    data = client.post("/api/trips/plan", headers=guest(),
                       json={**trip, "source":"Madras", "destination":"Trichy"}).json()
    assert data["trip_context"]["destination"] == "Tiruchirappalli"
    assert data["trip_context"]["source"] == "Chennai"


@pytest.mark.parametrize("overrides", [
    {"source": "Atlantis"}, {"destination": " "}, {"purpose": " "},
    {"service_mode":"other"}, {"preferences": "a"*601}, {"budget": "0"*41},
])
def test_bad_plan_input(overrides):
    assert client.post("/api/trips/plan", json={**trip, **overrides}, headers=guest()).status_code == 422


def test_guest_does_not_write_accounts():
    before = get_user_memory("priya")
    r = client.post("/api/trips/plan", json={**trip, "user_id":"priya"}, headers=guest())
    assert r.status_code == 403
    assert before == get_user_memory("priya")
    assert not get_user("guest")


def test_feedback_saved_once():
    hdr = bearer(create_token("arjun"))
    url = "/api/users/arjun/feedback"
    assert client.post(url, headers=hdr, json={"feedback":"unique-note-123"}).status_code == 200
    assert sum("unique-note-123" in n for n in get_user_memory("arjun")["feedback_notes"]) == 1
    assert client.post(url, headers=hdr, json={"feedback":"x"*601}).status_code == 422
    assert client.post(url, json={"feedback":"x"}).status_code == 401


def test_rate_limits(monkeypatch):
    monkeypatch.setattr(login_limiter, "limit", 1)
    monkeypatch.setattr(plan_limiter, "limit", 1)
    hdr = guest()
    assert client.post("/api/auth/demo").status_code == 429
    assert client.post("/api/trips/plan", headers=hdr, json=trip).status_code == 200
    denied = client.post("/api/trips/plan", headers=hdr, json=trip)
    assert denied.status_code == 429 and int(denied.headers["Retry-After"]) > 0


def test_security_headers():
    r = client.get("/api/health", headers={"Origin":"https://example.invalid"})
    assert not r.headers.get("access-control-allow-origin")
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["x-content-type-options"] == "nosniff"


def test_production_config():
    with pytest.raises(RuntimeError):
        Settings(ENV="production", JWT_SECRET="short").validate_for_runtime()
    with pytest.raises(RuntimeError):
        Settings(ENV="production", CORS_ORIGINS="*").validate_for_runtime()


def test_refinement_validation_and_section():
    hdr = guest()
    assert client.post("/api/trips/refine", json={"result":[]}, headers=hdr).status_code == 422
    data = client.post("/api/trips/plan", json=trip, headers=hdr).json()
    body = {"result": data["agent_result"], "trip_context": data["trip_context"],
            "feedback":"Change this to a business trip"}
    result = client.post("/api/trips/refine", json=body, headers=bearer(data["token"])).json()
    assert result["updated_section"] == "final_itinerary"
    assert client.post("/api/trips/refine", json=body, headers=guest()).status_code == 403
