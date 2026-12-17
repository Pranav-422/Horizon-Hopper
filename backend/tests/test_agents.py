import unittest

from app.agents.feedback_agent import detect_section, run_feedback_refinement
from app.agents.intent_agent import detect_intent
from app.agents.location_agent import get_location_info
from app.agents.memory_agent import _extract_preferences, load_memory
from app.agents.stay_agent import get_stay_options
from app.services.orchestrator import run_planner
from app.utils.maps_tool import resolve_location
from app.utils.traffic_tool import traffic_advisory


class HorizonHopperTests(unittest.TestCase):
    def test_intent_detection(self):
        intent = detect_intent("I need to go to Tidel Park by 9 AM from Tambaram for office")
        self.assertEqual(intent, "office_commute")

    def test_intent_ignores_substrings(self):
        # "network" contains "work" but isn't an office commute
        self.assertEqual(detect_intent("weekend networking trip to the beach"), "leisure_trip")

    def test_location_info(self):
        loc = get_location_info("Tambaram", "Tidel Park")
        self.assertEqual(loc["destination_area"], "OMR")
        self.assertGreater(loc["approximate_distance_km"], 0)

    def test_city_resolution(self):
        self.assertEqual(resolve_location("Chennai")["name"], "Chennai")
        self.assertEqual(resolve_location("Trichy")["name"], "Tiruchirappalli")
        self.assertEqual(resolve_location("Chengalpattu")["name"], "Chengalpattu")
        self.assertFalse(resolve_location("")["resolved"])
        self.assertFalse(resolve_location("Bangalore")["resolved"])

    def test_memory_load(self):
        mem = load_memory("arjun")
        self.assertIn("preferred_transport", mem)
        self.assertIn("past_trips", mem)

    def test_preference_extraction(self):
        self.assertEqual(_extract_preferences("I eat non-veg food")["food_preference"], "Non-Vegetarian")
        self.assertEqual(_extract_preferences("pure veg please")["food_preference"], "Vegetarian")
        self.assertIsNone(_extract_preferences("business meeting")["preferred_transport"])
        self.assertEqual(_extract_preferences("by bus")["preferred_transport"], "Bus")
        self.assertIsNone(_extract_preferences("")["accommodation_type"])
        self.assertIsNone(_extract_preferences("", budget="")["budget_range"])
        self.assertEqual(_extract_preferences("", budget="1,500 - 3,000")["budget_range"], "1,500-3,000")

    def test_non_veg_stay_hint(self):
        self.assertNotIn("veg-friendly", get_stay_options("Chennai", "5000", "non-veg", "leisure_trip"))
        self.assertIn("veg-friendly", get_stay_options("Chennai", "5000", "veg only", "leisure_trip"))

    def test_peak_hours(self):
        self.assertIn("Peak", traffic_advisory("9:00 AM", "", 20)["notes"])
        self.assertIn("Peak", traffic_advisory("6 pm", "", 20)["notes"])
        self.assertNotIn("Peak", traffic_advisory("11:00", "", 20)["notes"])
        self.assertNotIn("Peak", traffic_advisory("2 PM", "budget 1800", 20)["notes"])

    def test_run_planner(self):
        result = run_planner(
            source="Tambaram",
            destination="Tidel Park",
            purpose="Office Commute",
            budget="200-500",
            travel_time="By 9:00 AM",
            preferences="Prefer metro, avoid traffic",
            user_id="arjun",
        )
        self.assertEqual(result["intent"], "office_commute")
        self.assertIn("commute", result["final_itinerary"].lower())
        self.assertTrue(result["stay_options"])

    def test_guest_planner_has_no_memory(self):
        result = run_planner("Chennai", "Madurai", "Leisure", "", "", "", user_id=None)
        self.assertEqual(result["memory"], {})

    def test_feedback_refinement(self):
        result = run_planner(
            source="Chennai",
            destination="Mahabalipuram",
            purpose="Leisure / Tourism",
            budget="1500-3000",
            travel_time="Flexible",
            preferences="Need beach attractions",
            user_id="priya",
        )
        updated = run_feedback_refinement(
            result,
            "Show temple attractions only",
            {
                "source": "Chennai",
                "destination": "Mahabalipuram",
                "purpose": "Leisure / Tourism",
                "budget": "1500-3000",
                "travel_time": "Flexible",
                "preferences": "Need beach attractions",
            },
        )
        self.assertEqual(detect_section("Show temple attractions only"), "attractions")
        self.assertEqual(updated["_updated_section"], "attractions")
        self.assertTrue(updated["attractions"])


if __name__ == "__main__":
    unittest.main()
