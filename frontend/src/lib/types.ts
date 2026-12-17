export type ServiceMode = "travel_only" | "full_package";

export type MemorySummary = {
  preferred_transport?: string | null;
  food_preference?: string | null;
  budget_range?: string | null;
  accommodation_type?: string | null;
  avoid: string[];
  feedback_notes: string[];
  past_trips: Array<{ date: string; intent: string; input: string }>;
  trip_count: number;
};

export type UserProfile = {
  id: string;
  name: string;
  avatar: string;
  memory: MemorySummary;
};

export type PlannerResponse = {
  service_mode: ServiceMode;
  intent: string;
  trip_context: {
    user_id: string;
    source: string;
    destination: string;
    purpose: string;
    budget: string;
    travel_time: string;
    preferences: string;
  };
  location_info: {
    source_area?: string;
    destination_area?: string;
    approximate_distance_km?: number;
    estimated_drive_time_mins?: number;
    nearest_metro_source?: string;
    nearest_metro_destination?: string;
    nearby_landmarks?: string[];
    travel_notes?: string;
  };
  map: {
    center: { lat: number; lng: number };
    bounds: {
      southWest: { lat: number; lng: number };
      northEast: { lat: number; lng: number };
    };
    route: Array<{ lat: number; lng: number }>;
    markers: Array<{
      kind: string;
      label: string;
      area: string;
      lat: number;
      lng: number;
    }>;
    highlights: Array<{
      kind: string;
      label: string;
      area: string;
      lat: number;
      lng: number;
      distance_km: number;
      type: string;
    }>;
  };
  memory: MemorySummary;
  sections: {
    itinerary: string;
    commute: {
      items: Array<{
        mode: string;
        duration: string;
        price: string;
        summary: string;
      }>;
      traffic_outlook: string;
    };
    stay: Array<{
      name: string;
      area: string;
      price: string;
      rating: string;
      details: string;
      type: string;
    }>;
    attractions: Array<{
      name: string;
      distance: string;
      best_time: string;
      fit: string;
    }>;
  };
  raw: {
    commute_options: string;
    stay_options: string;
    attractions: string;
    final_itinerary: string;
  };
  agent_result: {
    intent: string;
    location_info: PlannerResponse["location_info"];
    commute_options: string;
    stay_options: string;
    attractions: string;
    final_itinerary: string;
    memory: MemorySummary;
    service_mode: ServiceMode;
  };
  updated_section?: string;
};
