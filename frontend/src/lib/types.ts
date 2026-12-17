export type ServiceMode = "full_package" | "travel_only";
export interface MemorySummary {
  preferred_transport: string | null;
  food_preference: string | null;
  budget_range: string | null;
  accommodation_type: string | null;
  avoid: string[];
  feedback_notes: string[];
  past_trips: {input: string; date: string; intent: string}[];
  trip_count: number;
}
export type UserProfile = {id: string; name: string; avatar: string; memory: MemorySummary};
type Point = {lat: number; lng: number};
export interface PlannerResponse {
  intent: string;
  memory: MemorySummary;
  trip_context: Record<string, string>;
  agent_result: Record<string, unknown>;
  map: {
    center: Point;
    bounds: {southWest: Point; northEast: Point};
    route: Point[];
    markers: (Point & {kind: string; label: string; area: string})[];
  };
  location_info: {
    approximate_distance_km: number; estimated_drive_time_mins: number;
    nearest_metro_source: string; nearest_metro_destination: string; travel_notes: string;
  };
  sections: {
    itinerary: string;
    commute: {traffic_outlook: string; items: {mode: string; duration: string; price: string; summary: string}[]};
    stay: {name: string; area: string; price: string; rating: string; details: string; type: string}[];
    attractions: {name: string; distance: string; best_time: string; fit: string}[];
  };
}
