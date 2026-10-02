"""
API test suite for the Horizon Hopper backend.

Uses FastAPI TestClient (no server needed) against an isolated temp DB
seeded with the demo users (see conftest.py).
"""

import time

import jwt
import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)

PASSWORDS = {"arjun": "arjun123", "priya": "priya456", "vikram": "vikram789"}
_tokens: dict[str, str] = {}


def auth(user: str) -> dict[str, str]:
    """Authorization header for a demo user (logs in once, then caches)."""
    if user not in _tokens:
        res = client.post("/api/auth/login", json={"username": user, "password": PASSWORDS[user]})
        assert res.status_code == 200, res.text
        _tokens[user] = res.json()["token"]
    return {"Authorization": f"Bearer {_tokens[user]}"}


def plan(payload: dict, user: str | None = None):
    base = {"budget": "", "travel_time": "", "preferences": "", "service_mode": "full_package"}
    return client.post("/api/trips/plan", json={**base, **payload}, headers=auth(user) if user else {})


# ═══════════════════════════════════════════════════════════════
#  1. Auth — POST /api/auth/login, GET /api/auth/me
# ═══════════════════════════════════════════════════════════════


class TestAuthLogin:
    def test_valid_login_arjun(self):
        res = client.post("/api/auth/login", json={"username": "arjun", "password": "arjun123"})
        assert res.status_code == 200
        data = res.json()
        assert data["user"]["id"] == "arjun"
        assert data["user"]["name"] == "Arjun Sharma"
        assert data["user"]["avatar"] == "🧑‍💼"
        assert "memory" in data["user"]
        assert data["token"]

    def test_valid_login_priya(self):
        res = client.post("/api/auth/login", json={"username": "priya", "password": "priya456"})
        assert res.status_code == 200
        assert res.json()["user"]["name"] == "Priya Nair"

    def test_valid_login_vikram(self):
        res = client.post("/api/auth/login", json={"username": "Vikram", "password": "vikram789"})
        assert res.status_code == 200
        assert res.json()["user"]["id"] == "vikram"

    def test_invalid_password(self):
        res = client.post("/api/auth/login", json={"username": "arjun", "password": "wrong"})
        assert res.status_code == 401

    def test_invalid_username(self):
        res = client.post("/api/auth/login", json={"username": "nobody", "password": "test"})
        assert res.status_code == 401

    def test_missing_fields(self):
        res = client.post("/api/auth/login", json={})
        assert res.status_code == 422

    def test_overlong_password_rejected(self):
        res = client.post("/api/auth/login", json={"username": "arjun", "password": "a" * 129})
        assert res.status_code == 422

    def test_memory_in_profile(self):
        res = client.post("/api/auth/login", json={"username": "arjun", "password": "arjun123"})
        mem = res.json()["user"]["memory"]
        assert {"preferred_transport", "past_trips", "trip_count"} <= mem.keys()
        assert isinstance(mem["avoid"], list)

    def test_me(self):
        res = client.get("/api/auth/me", headers=auth("arjun"))
        assert res.status_code == 200
        assert res.json()["id"] == "arjun"

    def test_me_requires_token(self):
        assert client.get("/api/auth/me").status_code == 401


# ═══════════════════════════════════════════════════════════════
#  2. Users — GET /api/users (demo picker)
# ═══════════════════════════════════════════════════════════════


class TestListUsers:
    def test_returns_demo_users(self):
        res = client.get("/api/users")
        assert res.status_code == 200
        ids = [u["id"] for u in res.json()["users"]]
        assert {"arjun", "priya", "vikram"} <= set(ids)

    def test_user_shape_has_no_private_data(self):
        user = client.get("/api/users").json()["users"][0]
        assert set(user.keys()) == {"id", "name", "avatar"}


# ═══════════════════════════════════════════════════════════════
#  3. User Memory — GET /api/users/{userId}/memory
# ═══════════════════════════════════════════════════════════════


class TestUserMemory:
    def test_arjun_memory(self):
        res = client.get("/api/users/arjun/memory", headers=auth("arjun"))
        assert res.status_code == 200
        data = res.json()
        assert data["preferred_transport"] == "Metro"
        assert data["food_preference"] == "Vegetarian"
        assert isinstance(data["past_trips"], list)
        assert data["trip_count"] >= 1

    def test_priya_memory(self):
        res = client.get("/api/users/priya/memory", headers=auth("priya"))
        assert res.status_code == 200
        assert res.json()["preferred_transport"] == "Cab"

    def test_memory_structure(self):
        data = client.get("/api/users/vikram/memory", headers=auth("vikram")).json()
        expected_keys = {
            "preferred_transport", "food_preference", "budget_range", "accommodation_type",
            "avoid", "feedback_notes", "past_trips", "trip_count",
        }
        assert expected_keys <= set(data.keys())

    def test_requires_auth(self):
        assert client.get("/api/users/arjun/memory").status_code == 401

    def test_cannot_read_other_users_memory(self):
        assert client.get("/api/users/arjun/memory", headers=auth("priya")).status_code == 403


# ═══════════════════════════════════════════════════════════════
#  4. Feedback — POST /api/users/{userId}/feedback
# ═══════════════════════════════════════════════════════════════


class TestFeedback:
    def test_save_positive_feedback(self):
        res = client.post(
            "/api/users/arjun/feedback",
            json={"feedback": "Great trip plan!", "section": "general", "satisfied": True},
            headers=auth("arjun"),
        )
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

    def test_feedback_saved_once(self):
        client.post(
            "/api/users/vikram/feedback",
            json={"feedback": "unique-note-123", "satisfied": False},
            headers=auth("vikram"),
        )
        notes = client.get("/api/users/vikram/memory", headers=auth("vikram")).json()["feedback_notes"]
        assert sum("unique-note-123" in n for n in notes) == 1

    def test_save_negative_feedback(self):
        res = client.post(
            "/api/users/priya/feedback",
            json={"feedback": "Hotel was too expensive", "section": "stay_options", "satisfied": False},
            headers=auth("priya"),
        )
        assert res.status_code == 200

    def test_missing_feedback_field(self):
        res = client.post("/api/users/arjun/feedback", json={}, headers=auth("arjun"))
        assert res.status_code == 422

    def test_requires_auth(self):
        res = client.post("/api/users/arjun/feedback", json={"feedback": "x"})
        assert res.status_code == 401

    def test_cannot_write_other_users_feedback(self):
        res = client.post("/api/users/arjun/feedback", json={"feedback": "x"}, headers=auth("priya"))
        assert res.status_code == 403

    def test_feedback_length_limited(self):
        res = client.post("/api/users/arjun/feedback", json={"feedback": "x" * 501}, headers=auth("arjun"))
        assert res.status_code == 422


# ═══════════════════════════════════════════════════════════════
#  5. Trip Plan — POST /api/trips/plan
# ═══════════════════════════════════════════════════════════════


class TestTripPlan:
    def test_office_commute(self):
        res = plan(
            {
                "source": "Tambaram",
                "destination": "Tidel Park",
                "purpose": "Office Commute",
                "budget": "200-500",
                "travel_time": "By 9:00 AM",
                "preferences": "Prefer metro, avoid traffic",
            },
            user="arjun",
        )
        assert res.status_code == 200
        data = res.json()
        assert data["service_mode"] == "full_package"
        assert data["intent"] == "office_commute"
        for key in ["trip_context", "location_info", "map", "memory", "sections", "raw", "agent_result"]:
            assert key in data

    def test_trip_context_uses_token_identity(self):
        res = plan(
            {
                "user_id": "vikram",  # ignored: identity comes from the JWT
                "source": "Tambaram",
                "destination": "Tidel Park",
                "purpose": "Office Commute",
                "service_mode": "travel_only",
            },
            user="arjun",
        )
        ctx = res.json()["trip_context"]
        assert ctx["source"] == "Tambaram"
        assert ctx["destination"] == "Tidel Park"
        assert ctx["user_id"] == "arjun"

    def test_commute_sections_parsed(self):
        commute = plan({"source": "Tambaram", "destination": "Guindy", "purpose": "Office Commute"}).json()[
            "sections"
        ]["commute"]
        assert len(commute["items"]) >= 1
        for item in commute["items"]:
            assert {"mode", "duration", "price", "summary"} <= item.keys()

    def test_train_option_survives_parsing(self):
        data = plan({"source": "Chennai", "destination": "Madurai", "purpose": "Leisure trip"}).json()
        modes = [i["mode"] for i in data["sections"]["commute"]["items"]]
        assert any(m.startswith("Train") for m in modes), modes
        train = next(i for i in data["sections"]["commute"]["items"] if i["mode"].startswith("Train"))
        assert train["duration"] == "510 min"  # Pandian Express, 8.5 hrs

    def test_intercity_times_are_realistic(self):
        loc = plan({"source": "Chennai", "destination": "Madurai", "purpose": "Leisure trip"}).json()[
            "location_info"
        ]
        assert 400 < loc["approximate_distance_km"] < 600
        assert 6 * 60 < loc["estimated_drive_time_mins"] < 11 * 60

    def test_stay_sections_parsed(self):
        stay = plan(
            {"source": "Chennai", "destination": "Mahabalipuram", "purpose": "Leisure / Tourism", "budget": "3000"}
        ).json()["sections"]["stay"]
        assert len(stay) >= 1
        for item in stay:
            assert {"name", "area", "price", "rating"} <= item.keys()
            assert "₹" not in item["price"]  # currency added by the UI, not doubled

    def test_attractions_parsed(self):
        attrs = plan(
            {"source": "Chennai", "destination": "Mahabalipuram", "purpose": "Leisure / Tourism"}
        ).json()["sections"]["attractions"]
        assert len(attrs) >= 1
        for item in attrs:
            assert "|" not in item["name"]
        assert any(item["best_time"] for item in attrs)

    def test_map_data(self):
        m = plan({"source": "Tambaram", "destination": "OMR", "purpose": "Office Commute"}).json()["map"]
        assert {"lat", "lng"} <= m["center"].keys()
        assert "bounds" in m
        assert len(m["route"]) >= 2
        assert len(m["markers"]) >= 2

    def test_location_info(self):
        loc = plan({"source": "Tambaram", "destination": "Tidel Park", "purpose": "Office Commute"}).json()[
            "location_info"
        ]
        assert loc["destination_area"] == "OMR"
        assert loc["approximate_distance_km"] > 0
        assert loc["estimated_drive_time_mins"] > 0

    def test_itinerary_present(self):
        itin = plan({"source": "Tambaram", "destination": "Guindy", "purpose": "Business Meeting"}).json()[
            "sections"
        ]["itinerary"]
        assert isinstance(itin, str) and itin

    def test_agent_result_preserved(self):
        ar = plan({"source": "Tambaram", "destination": "Guindy", "purpose": "Office Commute"}).json()[
            "agent_result"
        ]
        for key in ["intent", "commute_options", "stay_options", "attractions", "final_itinerary", "location_info"]:
            assert key in ar

    def test_leisure_trip(self):
        res = plan(
            {
                "source": "Chennai",
                "destination": "Mahabalipuram",
                "purpose": "Leisure / Tourism",
                "budget": "1500-3000",
                "travel_time": "Flexible",
                "preferences": "Need beach attractions",
            },
            user="priya",
        )
        assert res.status_code == 200
        assert res.json()["intent"] == "leisure_trip"

    def test_job_interview_trip(self):
        res = plan(
            {
                "source": "Velachery",
                "destination": "Siruseri SIPCOT",
                "purpose": "Job Interview",
                "budget": "500",
                "travel_time": "8 AM",
                "preferences": "cheap, bus preferred",
            },
            user="vikram",
        )
        assert res.status_code == 200
        assert res.json()["intent"] == "job_interview"

    def test_city_aliases(self):
        loc = plan({"source": "Trichy", "destination": "Chennai", "purpose": "Leisure trip"}).json()[
            "location_info"
        ]
        assert loc["approximate_distance_km"] > 250

    def test_unknown_location_rejected(self):
        res = plan({"source": "Atlantis", "destination": "Chennai", "purpose": "Leisure trip"})
        assert res.status_code == 422
        assert "Atlantis" in res.json()["detail"]

    @pytest.mark.parametrize(
        "override",
        [
            {"source": ""},
            {"destination": "x" * 81},
            {"preferences": "x" * 501},
            {"service_mode": "<script>"},
            {"purpose": ""},
        ],
    )
    def test_invalid_input_rejected(self, override):
        payload = {"source": "Chennai", "destination": "Madurai", "purpose": "Leisure trip", **override}
        assert plan(payload).status_code == 422


# ═══════════════════════════════════════════════════════════════
#  6. Security regressions
# ═══════════════════════════════════════════════════════════════


class TestSecurity:
    def test_guest_plan_does_not_create_account(self):
        res = plan({"user_id": "mallory", "source": "Chennai", "destination": "Madurai", "purpose": "trip"})
        assert res.status_code == 200
        assert res.json()["trip_context"]["user_id"] == "guest"
        assert client.post("/api/auth/login", json={"username": "mallory", "password": "mallory"}).status_code == 401
        assert client.post("/api/auth/login", json={"username": "guest", "password": "guest"}).status_code == 401
        ids = [u["id"] for u in client.get("/api/users").json()["users"]]
        assert "mallory" not in ids and "guest" not in ids

    def test_guest_plan_does_not_touch_user_memory(self):
        before = client.get("/api/users/priya/memory", headers=auth("priya")).json()["trip_count"]
        plan({"user_id": "priya", "source": "Chennai", "destination": "Madurai", "purpose": "trip"})
        after = client.get("/api/users/priya/memory", headers=auth("priya")).json()["trip_count"]
        assert before == after

    def test_forged_token_rejected(self):
        forged = jwt.encode(
            {"sub": "arjun", "exp": int(time.time()) + 3600},
            "horizon-hopper-secret-change-in-prod",
            algorithm="HS256",
        )
        res = client.get("/api/users/arjun/memory", headers={"Authorization": f"Bearer {forged}"})
        assert res.status_code == 401

    def test_garbage_token_rejected(self):
        res = plan(
            {"source": "Chennai", "destination": "Madurai", "purpose": "trip"},
        )
        assert res.status_code == 200
        res = client.post(
            "/api/trips/plan",
            json={"source": "Chennai", "destination": "Madurai", "purpose": "trip"},
            headers={"Authorization": "Bearer not-a-jwt"},
        )
        assert res.status_code == 401

    def test_rate_limit(self):
        from app.core.security import RateLimiter

        limiter = RateLimiter(limit=3)

        class _Req:
            client = type("C", (), {"host": "1.2.3.4"})()

        for _ in range(3):
            limiter(_Req())
        with pytest.raises(Exception) as exc:
            limiter(_Req())
        assert getattr(exc.value, "status_code", None) == 429

    def test_security_headers(self):
        res = client.get("/")
        assert res.headers["x-content-type-options"] == "nosniff"
        assert res.headers["x-frame-options"] == "DENY"

    def test_cors_not_wildcard(self):
        res = client.options(
            "/api/users",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
        )
        assert res.headers.get("access-control-allow-origin") != "*"
        assert res.headers.get("access-control-allow-origin") != "https://evil.example"


# ═══════════════════════════════════════════════════════════════
#  7. Trip Refine — POST /api/trips/refine
# ═══════════════════════════════════════════════════════════════


class TestTripRefine:
    def _make_plan(self) -> dict:
        res = plan(
            {
                "source": "Chennai",
                "destination": "Mahabalipuram",
                "purpose": "Leisure / Tourism",
                "budget": "1500-3000",
                "travel_time": "Flexible",
                "preferences": "Need beach attractions",
            },
            user="priya",
        )
        return res.json()

    def _refine(self, feedback: str, user: str | None = "priya"):
        p = self._make_plan()
        return client.post(
            "/api/trips/refine",
            json={
                "result": p["agent_result"],
                "feedback": feedback,
                "trip_context": p["trip_context"],
                "service_mode": "full_package",
            },
            headers=auth(user) if user else {},
        )

    def test_refine_attractions(self):
        res = self._refine("Show temple attractions only")
        assert res.status_code == 200
        data = res.json()
        assert data["updated_section"] == "attractions"
        assert isinstance(data["sections"]["attractions"], list)

    def test_refine_commute(self):
        res = self._refine("I prefer bus transport only")
        assert res.status_code == 200
        assert res.json()["updated_section"] == "commute_options"

    def test_refine_business_is_not_bus(self):
        res = self._refine("Make the business part of the itinerary shorter")
        assert res.json()["updated_section"] == "final_itinerary"

    def test_refine_stay(self):
        res = self._refine("Show only luxury hotels")
        assert res.status_code == 200
        assert res.json()["updated_section"] == "stay_options"

    def test_refine_preserves_structure(self):
        data = self._refine("Refresh the whole itinerary").json()
        for key in ["map", "sections", "raw", "agent_result", "trip_context"]:
            assert key in data
        assert data["trip_context"]["user_id"] == "priya"

    def test_refine_malformed_body_is_422_not_500(self):
        res = client.post(
            "/api/trips/refine",
            json={"result": {"location_info": "notadict"}, "feedback": "hotel", "trip_context": {"source": 123}},
        )
        assert res.status_code == 422


# ═══════════════════════════════════════════════════════════════
#  8. Health Check
# ═══════════════════════════════════════════════════════════════


class TestHealth:
    def test_root(self):
        res = client.get("/")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

    def test_healthz(self):
        res = client.get("/healthz")
        assert res.status_code == 200
