import csv
import json
import math
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
PLACES_FILE = DATA_DIR / "chennai_places.csv"
OFFICES_FILE = DATA_DIR / "offices.csv"

ALIASES = {
    "mahabs": "Mahabalipuram",
    "tnagar": "T. Nagar",
    "t nagar": "T. Nagar",
    "central": "Chennai Central",
    "siruseri sipcot": "SIPCOT IT Park",
}


def _normalize(text: str) -> str:
    lowered = " ".join((text or "").strip().lower().replace("-", " ").split())
    return ALIASES.get(lowered, lowered).lower()


def _read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


@lru_cache(maxsize=1)
def load_place_index() -> list[dict]:
    try:
        rows = _read_csv(PLACES_FILE)
    except Exception:
        rows = []
    offices = _read_csv(OFFICES_FILE)
    merged = []

    for row in rows:
        merged.append(
            {
                "name": row.get("place_name", ""),
                "area": row.get("area", ""),
                "type": row.get("type", ""),
                "latitude": float(row.get("latitude", 0)),
                "longitude": float(row.get("longitude", 0)),
                "nearest_metro": row.get("nearest_metro", "") or "NA",
            }
        )

    for row in offices:
        merged.append(
            {
                "name": row["office_name"],
                "area": row.get("area", ""),
                "type": "office",
                "latitude": float(row.get("latitude", 0)),
                "longitude": float(row.get("longitude", 0)),
                "nearest_metro": row.get("nearest_metro", "") or "NA",
            }
        )

    return merged


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_km = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    )
    return 2 * radius_km * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def resolve_location(query: str) -> dict:
    normalized = _normalize(query)
    TN_CITIES_COORDS = {
        "Chennai": (13.0827, 80.2707),
        "Tambaram": (12.9249, 80.1100),
        "Chengalpattu": (12.6939, 79.9757),
        "Mahabalipuram": (12.6269, 80.1927),
        "Kanchipuram": (12.8185, 79.7137),
        "Coimbatore": (11.0168, 76.9558),
        "Madurai": (9.9252, 78.1198),
        "Tiruchirappalli": (10.7905, 78.7047),
        "Salem": (11.6643, 78.1460),
        "Tirunelveli": (8.7139, 77.7567),
        "Tiruppur": (11.1085, 77.3411),
        "Vellore": (12.9165, 79.1325),
        "Erode": (11.3410, 77.7172),
        "Thoothukudi": (8.7642, 78.1348),
        "Dindigul": (10.3673, 77.9803),
        "Thanjavur": (10.7870, 79.1378),
        "Ranipet": (12.9272, 79.3323),
        "Karur": (10.9601, 78.0766),
        "Ooty": (11.4100, 76.6950),
        "Kodaikanal": (10.2381, 77.4892),
        "Kanyakumari": (8.0883, 77.5385),
        "Rameswaram": (9.2876, 79.3129),
        "Tiruvannamalai": (12.2253, 79.0747)
    }

    for city, (lat, lon) in TN_CITIES_COORDS.items():
        if city.lower() == normalized:
            return dict(name=city, area=city, type="area", latitude=lat, longitude=lon, nearest_metro="NA")
    candidates = load_place_index()

    for row in candidates:
        if _normalize(row["name"]) == normalized:
            return row

    for row in candidates:
        if normalized in _normalize(row["name"]):
            return row

    for row in candidates:
        if normalized in _normalize(row["area"]):
            return row

    title_query = query.strip().title() or "Unknown"

    lat, lon = 13.0827, 80.2707
    for city, coords in TN_CITIES_COORDS.items():
        if city.lower() in query.lower():
            lat, lon = coords
            break

    return {
        "name": title_query,
        "area": title_query,
        "type": "area",
        "latitude": lat,
        "longitude": lon,
        "nearest_metro": "NA",
    }


def get_nearby_landmarks(destination_area: str, limit: int = 3) -> list[str]:
    normalized_area = _normalize(destination_area)
    landmarks = []
    for row in load_place_index():
        area_name = _normalize(row["area"])
        if normalized_area in area_name or area_name in normalized_area:
            if row["name"] not in landmarks:
                landmarks.append(row["name"])
        if len(landmarks) >= limit:
            break
    return landmarks


@lru_cache(maxsize=512)
def fetch_wikipedia_nearby(
    latitude: float, longitude: float, limit: int = 8, radius_m: int = 30000
) -> list[dict]:
    """
    Fetch nearby places using Wikipedia GeoSearch.

    This provides dynamic attractions for destinations outside the bundled
    Chennai CSV data.
    """
    lat = round(float(latitude), 4)
    lon = round(float(longitude), 4)
    params = {
        "action": "query",
        "list": "geosearch",
        "gscoord": f"{lat}|{lon}",
        "gsradius": max(1000, min(int(radius_m), 100000)),
        "gslimit": max(1, min(int(limit), 50)),
        "format": "json",
    }
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "HorizonHopper/2.0 (travel-planner)",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception:
        return []

    rows = payload.get("query", {}).get("geosearch", [])
    nearby = []
    seen = set()
    for row in rows:
        name = (row.get("title") or "").strip()
        if not name:
            continue
        key = _normalize(name)
        if key in seen:
            continue
        seen.add(key)
        nearby.append(
            {
                "name": name,
                "distance_km": round(float(row.get("dist", 0.0)) / 1000, 1),
            }
        )
    return nearby


def get_location_snapshot(source: str, destination: str) -> dict:
    source_info = resolve_location(source)
    destination_info = resolve_location(destination)
    distance_km = haversine_km(
        source_info["latitude"],
        source_info["longitude"],
        destination_info["latitude"],
        destination_info["longitude"],
    )
    distance_km = max(1, round(distance_km, 1))
    drive_time_mins = max(12, round(distance_km * 3.4))

    notes = []
    if distance_km > 25:
        notes.append("Allow extra time on longer routes.")
    if "OMR" in destination_info["area"] or "Siruseri" in destination_info["area"]:
        notes.append("Expect slower traffic on the OMR stretch during peak hours.")
    if source_info["nearest_metro"] != "NA" and destination_info["nearest_metro"] != "NA":
        notes.append("Metro can reduce road traffic uncertainty for most of the route.")

    return {
        "source_area": source_info["area"],
        "destination_area": destination_info["area"],
        "approximate_distance_km": distance_km,
        "estimated_drive_time_mins": drive_time_mins,
        "nearest_metro_source": source_info["nearest_metro"],
        "nearest_metro_destination": destination_info["nearest_metro"],
        "nearby_landmarks": get_nearby_landmarks(destination_info["area"]),
        "travel_notes": " ".join(notes) or "Local planning data generated from bundled Chennai datasets.",
    }
