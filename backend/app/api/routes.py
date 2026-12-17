"""Same-origin travel API. Demo sessions never read or write the accounts database."""
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request

from app.agents.feedback_agent import run_feedback_refinement, save_feedback_to_memory
from app.agents.location_agent import get_location_info
from app.agents.memory_agent import authenticate, load_user_memory, _extract_preferences
from app.agents.single_call_agent import run_single_call
from app.core.config import settings
from app.core.security import create_token, decode_token, login_limiter, plan_limiter
from app.db.database import save_user_memory, get_user
from app.utils.maps_tool import UnknownLocationError, resolve_location_strict
from app.models.schemas import FeedbackRequest, LoginRequest, Preferences, TripPlanRequest, TripRefineRequest
from app.services.formatter import format_planner_response, _to_memory_summary
from app.services.orchestrator import run_planner

router = APIRouter(prefix="/api")


def session(request: Request) -> dict:
    auth = request.headers.get("authorization", "")
    token = decode_token(auth[7:]) if auth.startswith("Bearer ") else None
    if not token or (settings.STATELESS and not token.get("demo")):
        raise HTTPException(401, "Start a new session")
    if not token.get("demo") and not get_user(token["sub"]):
        raise HTTPException(401, "Account no longer exists")
    return token


def owner(user_id: str, user=Depends(session)):
    if user["sub"] != user_id:
        raise HTTPException(403, "This profile belongs to a different session")
    return user


def memory(user):
    if user.get("demo"):
        return user["memory"]
    return load_user_memory(user["sub"])


def save(user, mem):
    if not user.get("demo"):
        save_user_memory(user["sub"], mem)
        return {}
    # A short, signed history travels with the tab. No shared guest row or disk writes.
    return {"token": create_token(user["sub"], {"demo": True, "memory": mem})}


@router.post("/auth/demo", dependencies=[Depends(login_limiter)])
def start_demo():
    uid = "demo-" + uuid4().hex
    mem = _to_memory_summary({}).model_dump()
    return {"user": {"id": uid, "name": "Traveler", "avatar": "T", "memory": mem},
            **save({"sub": uid, "demo": True}, mem)}


@router.post("/auth/login", dependencies=[Depends(login_limiter)])
def login(body: LoginRequest):
    if settings.STATELESS:
        raise HTTPException(403, "Account login requires a configured accounts database")
    user = authenticate(body.username, body.password)
    if not user:
        raise HTTPException(401, "Invalid username or password")
    user["memory"] = _to_memory_summary(load_user_memory(user["id"])).model_dump()
    return {"user": user, "token": create_token(user["id"])}


@router.get("/auth/me")
def me(user=Depends(session)):
    profile = ({"id": user["sub"], "name": "Traveler", "avatar": "T"}
               if user.get("demo") else get_user(user["sub"]))
    return {**profile, "memory": _to_memory_summary(memory(user))}


@router.get("/users/{user_id}/memory")
def get_memory(user=Depends(owner)):
    return _to_memory_summary(memory(user))


@router.patch("/users/{user_id}/memory")
def edit_memory(body: Preferences, user=Depends(owner)):
    mem = {**memory(user), **body.model_dump(exclude_unset=True)}
    return {"memory": _to_memory_summary(mem), **save(user, mem)}


@router.post("/users/{user_id}/feedback")
def save_feedback(body: FeedbackRequest, user=Depends(owner)):
    if not user.get("demo"):
        save_feedback_to_memory(user["sub"], body.feedback, body.section, body.satisfied)
        return {"status": "ok", "memory": _to_memory_summary(memory(user))}
    mem = memory(user)
    entry = f"[{'saved' if body.satisfied else 'refined'}] {body.section[:24]}: {body.feedback[:80]}"
    mem["feedback_notes"] = [*mem["feedback_notes"], entry][-3:]
    return {"status": "ok", "memory": mem, **save(user, mem)}


def context(body, user):
    if body.user_id not in ("guest", user["sub"]):
        raise HTTPException(403, "Mismatched traveler")
    args = body.model_dump(exclude={"user_id", "service_mode"})
    for key in ("source", "destination"):
        try:
            args[key] = resolve_location_strict(args[key])["name"]
        except UnknownLocationError as exc:
            raise HTTPException(422, f"Unknown location: {exc.query}. Choose a supported city or Chennai area.") from None
    return args


@router.post("/trips/plan", dependencies=[Depends(plan_limiter)])
def plan_trip(body: TripPlanRequest, user=Depends(session)):
    args = context(body, user)
    extra = {}
    if user.get("demo"):
        mem = memory(user)
        result = run_single_call(**args, memory=mem, service_mode=body.service_mode)
        for key, value in _extract_preferences(body.preferences, body.budget).items():
            if value:
                mem[key] = value
        trip = {"date": datetime.now(timezone.utc).date().isoformat(),
                "intent": result["intent"], "input": f"{args['source']} to {args['destination']}"[:64]}
        mem["past_trips"] = [trip, *mem["past_trips"]][:5]
        mem["trip_count"] += 1
        result["memory"] = mem
        extra = save(user, mem)
    else:
        result = run_planner(**args, user_id=user["sub"], service_mode=body.service_mode)
    return {**format_planner_response(result, **args, user_id=user["sub"],
                                     service_mode=body.service_mode), **extra}


@router.post("/trips/refine", dependencies=[Depends(plan_limiter)])
def refine_trip(body: TripRefineRequest, user=Depends(session)):
    args = context(body.trip_context, user)
    result = body.result.model_dump()
    result["location_info"] = get_location_info(args["source"], args["destination"])
    updated = run_feedback_refinement(result, body.feedback, {**args, "service_mode": body.service_mode})
    if body.service_mode == "travel_only":
        updated["stay_options"] = ""
    updated["memory"] = memory(user)
    return format_planner_response(updated, **args, user_id=user["sub"],
                                   service_mode=body.service_mode, updated_section=updated["_updated_section"])
