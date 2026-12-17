from typing import Optional, TypedDict

from app.agents.memory_agent import load_user_memory, update_memory
from app.agents.single_call_agent import run_single_call


class TravelState(TypedDict):
    user_input: str
    source: str
    destination: str
    purpose: str
    budget: str
    travel_time: str
    preferences: str
    intent: Optional[str]
    location_info: Optional[dict]
    commute_options: Optional[str]
    stay_options: Optional[str]
    attractions: Optional[str]
    final_itinerary: Optional[str]
    memory: Optional[dict]



def run_planner(source, destination, purpose, budget, travel_time, preferences, user_id=None, service_mode="full_package"):
    """Plan a trip. `user_id` is None for guests (no memory is read or written)."""
    user_input = (
        f"Travel from {source} to {destination}. Purpose: {purpose}. Budget: {budget}. "
        f"Time: {travel_time}. Preferences: {preferences}."
    )
    memory = load_user_memory(user_id) if user_id else {}
    result = run_single_call(
        source=source,
        destination=destination,
        purpose=purpose,
        budget=budget,
        travel_time=travel_time,
        preferences=preferences,
        memory=memory,
        service_mode=service_mode,
    )

    if result.get("final_itinerary") and user_id:
        memory = update_memory(
            trip_summary=f"{source} to {destination} ({purpose})",
            preferences=preferences,
            intent=result.get("intent", "leisure_trip"),
            user_id=user_id,
            budget=budget,
            destination=destination,
        )

    result["memory"] = memory
    result["user_input"] = user_input
    return result
