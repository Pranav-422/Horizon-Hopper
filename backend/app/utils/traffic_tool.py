import re

# Chennai road peaks: 8–11 AM and 5–9 PM.
_PEAK_HOURS = set(range(8, 11)) | set(range(17, 21))


def _parse_hour(travel_time: str) -> int | None:
    """Parse '09:30', '9 am', '6:15 PM', '18' into a 24h hour."""
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", (travel_time or "").lower())
    if not m:
        return None
    hour = int(m.group(1))
    meridiem = m.group(3)
    if meridiem == "pm" and hour < 12:
        hour += 12
    elif meridiem == "am" and hour == 12:
        hour = 0
    return hour if 0 <= hour <= 23 else None


def traffic_advisory(travel_time: str, preferences: str, distance_km: float) -> dict:
    text = f"{travel_time} {preferences}".lower()
    hour = _parse_hour(travel_time)
    peak = (hour in _PEAK_HOURS) if hour is not None else ("peak" in text or "rush" in text)
    avoid_highways = "avoid highway" in text or "avoid highways" in text

    congestion = "moderate"
    if peak and distance_km >= 12:
        congestion = "high"
    elif distance_km <= 6:
        congestion = "low"

    note_parts = []
    if peak:
        note_parts.append("Peak-hour road congestion is likely.")
    if avoid_highways:
        note_parts.append("A surface-road route is better aligned with the preference to avoid highways.")
    if not note_parts:
        note_parts.append("Traffic looks manageable for a standard city transfer.")

    return {"congestion": congestion, "notes": " ".join(note_parts)}
