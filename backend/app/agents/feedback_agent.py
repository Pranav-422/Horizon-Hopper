import re

from app.agents.attraction_agent import get_attractions
from app.agents.commute_agent import get_commute_options
from app.agents.itinerary_agent import build_itinerary
from app.agents.location_agent import get_location_info
from app.agents.stay_agent import get_stay_options
from app.agents.memory_agent import load_user_memory, save_user_memory_wrapper as save_user_memory


_SECTION_KEYWORDS = {
    "stay_options": ["hotel", "stay", "accommodation", "lodge", "room", "hostel", "oyo", "resort"],
    "commute_options": ["transport", "commute", "travel", "route", "metro", "bus", "cab", "auto", "train", "bike"],
    "attractions": ["attraction", "visit", "place", "sightseeing", "temple", "beach", "mall", "park", "zoo", "tourist"],
    "final_itinerary": ["itinerary", "plan", "schedule", "timeline", "full", "everything", "whole", "all"],
}



def detect_section(feedback_text: str) -> str:
    lower = feedback_text.lower()
    for section, keywords in _SECTION_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(keyword)}(?:s|es)?\b", lower) for keyword in keywords):
            return section
    return "final_itinerary"



def _merged_preferences(original_result: dict, trip_context: dict, feedback: str) -> str:
    pieces = [trip_context.get("preferences", ""), feedback]
    location = original_result.get("location_info", {})
    if location.get("travel_notes"):
        pieces.append(location["travel_notes"])
    return " | ".join(piece for piece in pieces if piece)



def _narrow(raw: str, feedback: str, options: tuple[str, ...]) -> str:
    """Filter whole numbered suggestions, retaining detail lines and traffic notes."""
    requested = [term for term in options if re.search(rf"\b{term}(?:s|es)?\b", feedback, re.I)]
    if not requested:
        return raw
    exclude = bool(re.search(r"\b(?:avoid|no|skip|exclude|without)\b", feedback, re.I))
    items, footer = [], []
    for line in raw.splitlines():
        if re.match(r"^\d+\. ", line):
            items.append([line.split(". ", 1)[1]])
        elif line.startswith("Traffic outlook:"):
            footer.append(line)
        elif items:
            items[-1].append(line)
    matches = []
    for item in items:
        heading = item[0].split(":", 1)[0].lower()
        if any(term in heading for term in requested) != exclude:
            matches.append("\n".join(item))
    if not matches:
        return raw
    return "\n".join([f"{i}. {item}" for i, item in enumerate(matches, 1)] + footer)


def run_feedback_refinement(original_result: dict, feedback: str, trip_context: dict) -> dict:
    section = detect_section(feedback)
    preferences = _merged_preferences(original_result, trip_context, feedback)
    source = trip_context.get("source", "")
    destination = trip_context.get("destination", "")
    budget = trip_context.get("budget", "")
    travel_time = trip_context.get("travel_time", "")
    intent = original_result.get("intent", "leisure_trip")
    location_info = original_result.get("location_info") or get_location_info(source, destination)

    updated = dict(original_result)
    if trip_context.get("service_mode") == "travel_only":
        updated["stay_options"] = ""
        if section == "stay_options":
            section = "final_itinerary"
    if section == "commute_options":
        updated[section] = get_commute_options(source, destination, budget, preferences, travel_time, location_info)
        updated[section] = _narrow(updated[section], feedback, ("bus", "train", "cab", "metro", "bike", "auto", "car"))
    elif section == "stay_options":
        if "luxury" in feedback.lower() and "avoid" not in feedback.lower():
            budget = ""
        stays = get_stay_options(destination, budget, preferences, intent)
        updated[section] = _narrow(stays, feedback, ("luxury", "premium", "budget", "hostel"))
    elif section == "attractions":
        updated[section] = get_attractions(destination, intent, location_info)
        updated[section] = _narrow(updated[section], feedback, ("temple", "beach", "nature", "museum", "park", "heritage"))
    updated["final_itinerary"] = build_itinerary(
            user_input=f"Travel from {source} to {destination}",
            intent=intent,
            source=source,
            destination=destination,
            commute=updated.get("commute_options", ""),
            stay=updated.get("stay_options", ""),
            attractions=updated.get("attractions", ""),
            budget=trip_context.get("budget", ""),
            travel_time=travel_time,
            preferences=preferences,
        )
    updated["_updated_section"] = section
    return updated



def save_feedback_to_memory(user_id: str, feedback: str, section: str, satisfied: bool):
    mem = load_user_memory(user_id)
    notes = mem.get("feedback_notes", [])
    marker = "[saved]" if satisfied else "[refined]"
    entry = f"{marker} {section}: {feedback[:100]}"
    if entry not in notes:
        notes.append(entry)
    mem["feedback_notes"] = notes[-20:]
    save_user_memory(user_id, mem)
