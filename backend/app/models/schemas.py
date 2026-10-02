"""Pydantic request / response schemas for the Horizon Hopper API."""

from __future__ import annotations

from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ServiceMode = Literal["travel_only", "full_package"]

# Trimmed, length-bounded strings for anything that ends up in an LLM prompt or the DB.
Place = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]


# ── Auth ──────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


# ── Trip Planning ─────────────────────────────────────────────

class TripPlanRequest(BaseModel):
    # Ignored: the user is taken from the JWT. Kept so old clients don't 422.
    user_id: Optional[str] = None
    source: Place
    destination: Place
    purpose: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    budget: ShortText = ""
    travel_time: ShortText = ""
    preferences: LongText = ""
    service_mode: ServiceMode = "full_package"


class RefineTripContext(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source: Place
    destination: Place
    purpose: ShortText = ""
    budget: ShortText = ""
    travel_time: ShortText = ""
    preferences: LongText = ""


class RefineAgentResult(BaseModel):
    """The previous plan the client sends back for refinement."""

    model_config = ConfigDict(extra="ignore")

    intent: Literal["office_commute", "business_trip", "job_interview", "leisure_trip"] = "leisure_trip"
    location_info: dict = Field(default_factory=dict)
    commute_options: Annotated[str, StringConstraints(max_length=8000)] = ""
    stay_options: Annotated[str, StringConstraints(max_length=8000)] = ""
    attractions: Annotated[str, StringConstraints(max_length=8000)] = ""
    final_itinerary: Annotated[str, StringConstraints(max_length=12000)] = ""


class TripRefineRequest(BaseModel):
    result: RefineAgentResult
    feedback: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    trip_context: RefineTripContext
    service_mode: ServiceMode = "full_package"


# ── Feedback ──────────────────────────────────────────────────

class FeedbackRequest(BaseModel):
    feedback: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    section: Literal["general", "commute_options", "stay_options", "attractions", "final_itinerary"] = "general"
    satisfied: bool = True


# ── Response sub-models ──────────────────────────────────────

class LatLng(BaseModel):
    lat: float
    lng: float


class MapBounds(BaseModel):
    southWest: LatLng
    northEast: LatLng


class MapMarker(BaseModel):
    kind: str
    label: str
    area: str
    lat: float
    lng: float


class MapHighlight(BaseModel):
    kind: str
    label: str
    area: str
    lat: float
    lng: float
    distance_km: float
    type: str


class MapData(BaseModel):
    center: LatLng
    bounds: MapBounds
    route: list[LatLng]
    markers: list[MapMarker]
    highlights: list[MapHighlight]


class CommuteItem(BaseModel):
    mode: str
    duration: str
    price: str
    summary: str


class CommuteSections(BaseModel):
    items: list[CommuteItem]
    traffic_outlook: str


class StayItem(BaseModel):
    name: str
    area: str
    price: str
    rating: str
    details: str
    type: str


class AttractionItem(BaseModel):
    name: str
    distance: str
    best_time: str
    fit: str


class Sections(BaseModel):
    itinerary: str
    commute: CommuteSections
    stay: list[StayItem]
    attractions: list[AttractionItem]


class RawSections(BaseModel):
    commute_options: str
    stay_options: str
    attractions: str
    final_itinerary: str


class TripContext(BaseModel):
    user_id: str
    source: str
    destination: str
    purpose: str
    budget: str
    travel_time: str
    preferences: str


class MemorySummary(BaseModel):
    preferred_transport: Optional[str] = None
    food_preference: Optional[str] = None
    budget_range: Optional[str] = None
    accommodation_type: Optional[str] = None
    avoid: list[str] = Field(default_factory=list)
    feedback_notes: list[str] = Field(default_factory=list)
    past_trips: list[dict] = Field(default_factory=list)
    trip_count: int = 0


class AgentResult(BaseModel):
    intent: str
    location_info: dict
    commute_options: str
    stay_options: str
    attractions: str
    final_itinerary: str
    memory: Optional[dict] = None
    service_mode: ServiceMode = "full_package"


class PlannerResponse(BaseModel):
    service_mode: ServiceMode
    intent: str
    trip_context: TripContext
    location_info: dict
    map: MapData
    memory: MemorySummary
    sections: Sections
    raw: RawSections
    agent_result: AgentResult
    updated_section: Optional[str] = None


class UserProfile(BaseModel):
    id: str
    name: str
    avatar: str
    memory: MemorySummary


class PublicUser(BaseModel):
    """What the login screen's demo picker may see — no memory/PII."""

    id: str
    name: str
    avatar: str
