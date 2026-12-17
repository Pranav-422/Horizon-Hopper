"""Memory agent — backed by SQLite.

Public interface is unchanged so the rest of the codebase
(orchestrator, routes, formatter) continues to work.
"""

import logging
import re

from app.db.database import (
    authenticate_user,
    get_all_users as _db_get_all_users,
    get_user_memory,
    save_user_memory,
    add_trip,
)

logger = logging.getLogger("horizon_hopper")


# ── Keyword extractors ───────────────────────────────────────
# Matched on whole words (see _has_word) so "business" doesn't hit "bus"
# and "non-veg" doesn't hit "veg". More specific keys come first.

_TRANSPORT_KEYWORDS = {
    "metro": "Metro",
    "mrts": "MRTS",
    "bus": "Bus",
    "train": "Train",
    "auto": "Auto",
    "cab": "Cab",
    "ola": "Cab",
    "uber": "Cab",
    "bike": "Bike Taxi",
    "rapido": "Bike Taxi",
    "walk": "Walking",
}
_FOOD_KEYWORDS = {
    "non-veg": "Non-Vegetarian",
    "non veg": "Non-Vegetarian",
    "nonveg": "Non-Vegetarian",
    "non-vegetarian": "Non-Vegetarian",
    "vegan": "Vegan",
    "jain": "Jain",
    "veg": "Vegetarian",
    "vegetarian": "Vegetarian",
}
_STAY_KEYWORDS = {
    "hostel": "Hostel",
    "lodge": "Lodge",
    "guest house": "Guest House",
    "resort": "Resort",
    "luxury": "Luxury Hotel",
    "oyo": "Budget Hotel",
    "budget hotel": "Budget Hotel",
    "cheap": "Budget Hotel",
    "hotel": "Hotel",
}
_AVOID_KEYWORDS = ["highway", "traffic", "toll", "peak", "crowd", "noise"]


def _has_word(text: str, keyword: str) -> bool:
    return re.search(rf"(?<![\w-]){re.escape(keyword)}s?(?![\w-])", text) is not None


def _first_match(text: str, table: dict[str, str]) -> str | None:
    for keyword, value in table.items():
        if _has_word(text, keyword):
            return value
    return None


def _extract_preferences(preferences: str, budget: str = "") -> dict:
    """Extract stable preferences from the user's own free text.

    Only `preferences` (and the explicit `budget` field) are inspected — not the
    generated trip summary, which contains words like "Budget:" and times.
    """
    lower = (preferences or "").lower()
    budget_match = re.search(r"\d[\d,]*(?:\s*[-–]\s*\d[\d,]*)?", budget or "")
    return {
        "preferred_transport": _first_match(lower, _TRANSPORT_KEYWORDS),
        "food_preference": _first_match(lower, _FOOD_KEYWORDS),
        "accommodation_type": _first_match(lower, _STAY_KEYWORDS),
        "avoid": [k for k in _AVOID_KEYWORDS if _has_word(lower, k)],
        "budget_range": budget_match.group(0).replace(" ", "") if budget_match else None,
    }


# ── Public API (same signatures as before) ────────────────────


def authenticate(username: str, password: str):
    """Verify credentials — returns {id, name, avatar} or None."""
    return authenticate_user(username, password)


def get_all_users():
    """Return {user_id: {name, avatar, memory}} for all users."""
    return _db_get_all_users()


def load_user_memory(user_id: str | None) -> dict:
    return get_user_memory((user_id or "guest").lower())


def save_user_memory_wrapper(user_id: str, memory: dict):
    save_user_memory((user_id or "guest").lower(), memory)


# Aliases for backward compat
load_memory = load_user_memory


def update_memory(
    trip_summary: str,
    preferences: str,
    intent: str,
    user_id: str | None,
    budget: str = "",
    destination: str = "",
) -> dict:
    """Merge newly stated preferences into memory and record the trip.

    Guests (user_id None) get an empty memory and nothing is persisted.
    """
    if not user_id:
        return load_user_memory(None)
    user_id = user_id.lower()
    try:
        new = _extract_preferences(preferences, budget)
        existing = get_user_memory(user_id)

        for key in ["preferred_transport", "food_preference", "budget_range", "accommodation_type"]:
            if new.get(key):
                existing[key] = new[key]
        if new.get("avoid"):
            existing["avoid"] = sorted(set(existing.get("avoid", []) + new["avoid"]))

        save_user_memory(user_id, existing)
        add_trip(user_id, intent, trip_summary[:120], destination)
    except Exception:
        logger.exception("Failed to update memory for %s", user_id)
    return get_user_memory(user_id)
