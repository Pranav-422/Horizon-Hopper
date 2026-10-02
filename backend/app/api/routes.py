"""FastAPI route handlers for the Horizon Hopper backend API."""

from __future__ import annotations

import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request

from app.agents.feedback_agent import run_feedback_refinement, save_feedback_to_memory
from app.agents.memory_agent import authenticate, get_all_users, load_user_memory
from app.core.config import settings
from app.db.database import get_user
from app.core.security import (
    create_token,
    login_limiter,
    optional_user,
    plan_limiter,
    require_same_user,
    require_user,
)
from app.models.schemas import (
    FeedbackRequest,
    LoginRequest,
    PublicUser,
    TripPlanRequest,
    TripRefineRequest,
    UserProfile,
)
from app.services.formatter import format_planner_response, _to_memory_summary
from app.services.orchestrator import run_planner
from app.utils.maps_tool import UnknownLocationError, resolve_location_strict

logger = logging.getLogger("horizon_hopper")

router = APIRouter(prefix="/api")

GUEST_ID = "guest"


def _require_known_places(*places: str) -> None:
    """422 instead of silently planning a trip from/to the wrong coordinates."""
    try:
        for place in places:
            resolve_location_strict(place)
    except UnknownLocationError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Couldn't find '{exc.query}'. Try a Tamil Nadu city (e.g. Madurai, Trichy) or a Chennai area (e.g. Velachery).",
        ) from None


# ── Auth ──────────────────────────────────────────────────────


@router.post("/auth/login", dependencies=[Depends(login_limiter)])
def login(body: LoginRequest):
    user = authenticate(body.username, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    memory = load_user_memory(user["id"])
    profile = UserProfile(
        id=user["id"],
        name=user.get("name", user["id"]),
        avatar=user.get("avatar", "U"),
        memory=_to_memory_summary(memory),
    )

    token = create_token(user["id"], {"name": user.get("name", user["id"])})

    return {
        "user": profile.model_dump(),
        "token": token,
    }


@router.get("/auth/me")
def me(user_id: str = Depends(require_user)):
    user = get_user(user_id)
    if not user:
        raise HTTPException(status_code=401, detail="User no longer exists")
    return UserProfile(
        id=user_id,
        name=user["name"],
        avatar=user["avatar"],
        memory=_to_memory_summary(load_user_memory(user_id)),
    ).model_dump()


# ── Users ─────────────────────────────────────────────────────


@router.get("/users")
def list_users():
    """Demo-profile picker for the login screen. Exposes no memory data."""
    if not settings.DEMO_MODE:
        return {"users": []}
    profiles = [
        PublicUser(id=uid, name=data.get("name", uid), avatar=data.get("avatar", "U")).model_dump()
        for uid, data in get_all_users().items()
    ]
    return {"users": profiles}


@router.get("/users/{user_id}/memory")
def get_memory(user_id: str, request: Request):
    current = require_same_user(user_id, request)
    memory = load_user_memory(current)
    return _to_memory_summary(memory).model_dump()


# ── Feedback ──────────────────────────────────────────────────


@router.post("/users/{user_id}/feedback")
def save_feedback(user_id: str, body: FeedbackRequest, request: Request):
    current = require_same_user(user_id, request)
    save_feedback_to_memory(current, body.feedback, body.section, body.satisfied)
    return {"status": "ok"}


# ── Trip Planning ─────────────────────────────────────────────


@router.post("/trips/plan", dependencies=[Depends(plan_limiter)])
def plan_trip(body: TripPlanRequest, user_id: str | None = Depends(optional_user)):
    # Identity comes only from the JWT; body.user_id is ignored.
    # Guests get a plan but nothing is persisted for them.
    _require_known_places(body.source, body.destination)
    result = run_planner(
        source=body.source,
        destination=body.destination,
        purpose=body.purpose,
        budget=body.budget,
        travel_time=body.travel_time,
        preferences=body.preferences,
        user_id=user_id,
        service_mode=body.service_mode,
    )
    return format_planner_response(
        agent_output=result,
        source=body.source,
        destination=body.destination,
        purpose=body.purpose,
        budget=body.budget,
        travel_time=body.travel_time,
        preferences=body.preferences,
        user_id=user_id or GUEST_ID,
        service_mode=body.service_mode,
    )


# ── Trip Refinement ───────────────────────────────────────────


@router.post("/trips/refine", dependencies=[Depends(plan_limiter)])
def refine_trip(body: TripRefineRequest, user_id: str | None = Depends(optional_user)):
    ctx = body.trip_context.model_dump()
    _require_known_places(ctx["source"], ctx["destination"])
    updated = run_feedback_refinement(
        original_result=body.result.model_dump(),
        feedback=body.feedback,
        trip_context=ctx,
    )
    updated["memory"] = load_user_memory(user_id) if user_id else {}

    return format_planner_response(
        agent_output=updated,
        source=ctx["source"],
        destination=ctx["destination"],
        purpose=ctx["purpose"],
        budget=ctx["budget"],
        travel_time=ctx["travel_time"],
        preferences=ctx["preferences"],
        user_id=user_id or GUEST_ID,
        service_mode=body.service_mode,
        updated_section=updated.get("_updated_section"),
    )


# ── Knowledge Graph (Graphify) ────────────────────────────────

GRAPH_DIR = Path(__file__).resolve().parents[3] / "graphify-out"


@router.get("/graph/data")
def get_graph_data():
    """Serve the graphify knowledge graph JSON (development only)."""
    graph_json = GRAPH_DIR / "graph.json"
    if settings.is_production or not graph_json.exists():
        raise HTTPException(status_code=404, detail="Knowledge graph not available.")
    with open(graph_json, encoding="utf-8") as f:
        return json.load(f)


@router.get("/graph/report")
def get_graph_report():
    """Serve the graphify architecture report (development only)."""
    report_md = GRAPH_DIR / "GRAPH_REPORT.md"
    if settings.is_production or not report_md.exists():
        raise HTTPException(status_code=404, detail="Graph report not available.")
    return {"report": report_md.read_text(encoding="utf-8")}
