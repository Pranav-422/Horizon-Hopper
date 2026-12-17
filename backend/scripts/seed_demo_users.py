"""Create missing development users for which DEMO_PASSWORD_<ID> is provided."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.database import create_user, get_db, init_db  # noqa: E402

DEMO_USERS = [
    {
        "id": "arjun",
        "name": "Arjun Sharma",
        "avatar": "🧑‍💼",
        "memory": {
            "preferred_transport": "Metro",
            "food_preference": "Vegetarian",
            "avoid": ["highway", "peak", "traffic"],
            "budget_range": "1500-3000",
            "accommodation_type": "Budget Hotel",
        },
        "trips": [("office_commute", "Tambaram to Tidel Park (office commute)", "Tidel Park")],
    },
    {
        "id": "priya",
        "name": "Priya Nair",
        "avatar": "👩‍💻",
        "memory": {
            "preferred_transport": "Cab",
            "food_preference": "Non-Vegetarian",
            "avoid": ["crowd"],
            "budget_range": "5000-12000",
            "accommodation_type": "Hotel",
        },
        "trips": [("business_trip", "Chennai to Coimbatore (client meeting)", "Coimbatore")],
    },
    {
        "id": "vikram",
        "name": "Vikram Rajan",
        "avatar": "🧑‍🎓",
        "memory": {
            "preferred_transport": "Train",
            "food_preference": "Vegetarian",
            "avoid": ["toll", "traffic"],
            "budget_range": "800-2000",
            "accommodation_type": "Hostel",
        },
        "trips": [("leisure_trip", "Chennai to Madurai (temple visit)", "Madurai")],
    },
]


def seed() -> None:
    from app.core.config import settings
    if settings.is_production or settings.STATELESS:
        raise RuntimeError("Only local development databases can be seeded")
    init_db()
    for user in DEMO_USERS:
        password = os.getenv(f"DEMO_PASSWORD_{user['id'].upper()}")
        if not password:
            continue
        created = create_user(user["id"], user["name"], password, user["avatar"], user["memory"])
        if created:
            with get_db() as conn:
                for intent, summary, destination in user["trips"]:
                    conn.execute(
                        "INSERT INTO trips (user_id, date, intent, summary, destination) "
                        "VALUES (?, datetime('now'), ?, ?, ?)",
                        (user["id"], intent, summary, destination),
                    )
        print(f"{'created' if created else 'exists '} {user['id']}")


if __name__ == "__main__":
    seed()
