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
    "mahabs": "mahabalipuram",
    "mamallapuram": "mahabalipuram",
    "tnagar": "t. nagar",
    "t nagar": "t. nagar",
    "central": "chennai central",
    "siruseri sipcot": "sipcot it park",
    "madras": "chennai",
    "trichy": "tiruchirappalli",
    "tiruchi": "tiruchirappalli",
    "kovai": "coimbatore",
    "tanjore": "thanjavur",
    "tuticorin": "thoothukudi",
    "nellai": "tirunelveli",
    "kanchi": "kanchipuram",
    "kancheepuram": "kanchipuram",
    "udhagamandalam": "ooty",
    "cape comorin": "kanyakumari",
    "pondicherry": "puducherry",
    "pondy": "puducherry",
    "chromepet": "chrompet",
}

# City-level coordinates (Tamil Nadu + Puducherry).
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
    "Kumbakonam": (10.9617, 79.3881),
    "Ranipet": (12.9272, 79.3323),
    "Karur": (10.9601, 78.0766),
    "Ooty": (11.4100, 76.6950),
    "Kodaikanal": (10.2381, 77.4892),
    "Kanyakumari": (8.0883, 77.5385),
    "Nagercoil": (8.1833, 77.4119),
    "Rameswaram": (9.2876, 79.3129),
    "Tiruvannamalai": (12.2253, 79.0747),
    "Hosur": (12.7409, 77.8253),
    "Cuddalore": (11.7480, 79.7714),
    "Nagapattinam": (10.7672, 79.8449),
    "Puducherry": (11.9416, 79.8083),
}

# Chennai localities (approximate centroids) and their nearest metro station.
CHENNAI_LOCALITIES = {
    "Chennai Central": (13.0827, 80.2757, "Chennai Central"),
    "Egmore": (13.0732, 80.2609, "Egmore"),
    "T. Nagar": (13.0418, 80.2341, "Ashok Nagar"),
    "Adyar": (13.0012, 80.2565, "NA"),
    "Mylapore": (13.0368, 80.2676, "NA"),
    "Nungambakkam": (13.0569, 80.2425, "NA"),
    "Kilpauk": (13.0850, 80.2420, "Kilpauk Medical College"),
    "Anna Nagar": (13.0850, 80.2101, "NA"),
    "Koyambedu": (13.0694, 80.1948, "Koyambedu"),
    "Vadapalani": (13.0500, 80.2121, "Vadapalani"),
    "Ashok Nagar": (13.0358, 80.2120, "Ashok Nagar"),
    "Kodambakkam": (13.0521, 80.2255, "NA"),
    "Saidapet": (13.0213, 80.2231, "NA"),
    "Guindy": (13.0067, 80.2206, "Guindy"),
    "Alandur": (13.0035, 80.2010, "Alandur"),
    "St. Thomas Mount": (12.9952, 80.1983, "St. Thomas Mount"),
    "Meenambakkam": (12.9941, 80.1709, "Meenambakkam"),
    "Chennai Airport": (12.9941, 80.1709, "Airport"),
    "Velachery": (12.9815, 80.2180, "NA"),
    "Thiruvanmiyur": (12.9830, 80.2594, "NA"),
    "Taramani": (12.9860, 80.2470, "NA"),
    "Perungudi": (12.9654, 80.2461, "NA"),
    "Sholinganallur": (12.9010, 80.2279, "NA"),
    "Siruseri": (12.8250, 80.2190, "NA"),
    "Kelambakkam": (12.7870, 80.2200, "NA"),
    "Medavakkam": (12.9171, 80.1923, "NA"),
    "Pallavaram": (12.9675, 80.1491, "NA"),
    "Chrompet": (12.9516, 80.1462, "NA"),
    "Porur": (13.0382, 80.1565, "NA"),
    "Ambattur": (13.1143, 80.1548, "NA"),
    "Avadi": (13.1067, 80.0970, "NA"),
    "Perambur": (13.1210, 80.2329, "Perambur"),
    "Kolathur": (13.1240, 80.2120, "Kolathur"),
    "Washermanpet": (13.1100, 80.2870, "Washermanpet"),
    "Royapuram": (13.1137, 80.2954, "NA"),
    "Tiruvottiyur": (13.1569, 80.3013, "Tiruvottiyur"),
}


class UnknownLocationError(ValueError):
    """Raised when a place can't be matched to any known city/locality."""

    def __init__(self, query: str):
        super().__init__(query)
        self.query = query


def _normalize(text: str) -> str:
    lowered = " ".join((text or "").strip().lower().replace("-", " ").split())
    return ALIASES.get(lowered, lowered)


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


def _place(name: str, lat: float, lng: float, nearest_metro: str = "NA", kind: str = "area") -> dict:
    return {
        "name": name,
        "area": name,
        "type": kind,
        "latitude": lat,
        "longitude": lng,
        "nearest_metro": nearest_metro,
        "resolved": True,
    }


def resolve_location(query: str) -> dict:
    """Resolve a free-text place to coordinates.

    Order: exact office/place name -> TN city -> Chennai locality -> office
    area -> partial office name. Unknown places return `resolved: False` with
    Chennai-centre coordinates; use `resolve_location_strict` to reject them.
    """
    normalized = _normalize(query.split(",")[0] if query else "")
    candidates = load_place_index()

    if normalized:
        for row in candidates:
            if _normalize(row["name"]) == normalized:
                return {**row, "resolved": True}

        for city, (lat, lng) in TN_CITIES_COORDS.items():
            if _normalize(city) == normalized:
                metro = "Chennai Central" if city == "Chennai" else "NA"
                return _place(city, lat, lng, metro, kind="city")

        for locality, (lat, lng, metro) in CHENNAI_LOCALITIES.items():
            if _normalize(locality) == normalized:
                return _place(locality, lat, lng, metro)

        for row in candidates:
            if _normalize(row["area"]) == normalized:
                return _place(row["area"], row["latitude"], row["longitude"], row["nearest_metro"])

        if len(normalized) >= 4:
            for row in candidates:
                if normalized in _normalize(row["name"]):
                    return {**row, "resolved": True}

    title_query = (query or "").strip().title() or "Unknown"
    lat, lon = TN_CITIES_COORDS["Chennai"]
    return {**_place(title_query, lat, lon), "resolved": False}


def resolve_location_strict(query: str) -> dict:
    """Like resolve_location, but raise UnknownLocationError for unknown places."""
    info = resolve_location(query)
    if not info.get("resolved"):
        raise UnknownLocationError(query)
    return info


def road_distance_km(straight_km: float) -> float:
    """Approximate road distance from straight-line distance."""
    return straight_km * 1.2


def estimate_drive_minutes(road_km: float) -> int:
    """~20 km/h for the first 30 km of city driving, ~60 km/h on highways after."""
    city_km = min(road_km, 30)
    highway_km = max(0.0, road_km - 30)
    return max(12, round(city_km * 3 + highway_km * 1.0))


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
    straight_km = haversine_km(
        source_info["latitude"],
        source_info["longitude"],
        destination_info["latitude"],
        destination_info["longitude"],
    )
    distance_km = max(1, round(road_distance_km(straight_km), 1))
    drive_time_mins = estimate_drive_minutes(distance_km)

    notes = []
    if distance_km > 150:
        notes.append("Long inter-city journey: an overnight train or early start is recommended.")
    elif distance_km > 25:
        notes.append("Start early because this is a long corridor trip.")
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
        "travel_notes": " ".join(notes) or "Local planning data generated from bundled Tamil Nadu datasets.",
    }
