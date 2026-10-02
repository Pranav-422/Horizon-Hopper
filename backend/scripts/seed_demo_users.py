"""Create the demo profiles shown on the login screen.

Usage (from backend/):
    python scripts/seed_demo_users.py            # create missing demo users
    python scripts/seed_demo_users.py --reset    # delete + recreate them

Passwords default to the public demo values used by the login screen's
profile picker. Override them with DEMO_PASSWORD_<ID> (e.g.
DEMO_PASSWORD_ARJUN), or don't seed demo users at all in production
and set DEMO_MODE=false.

Also removes the legacy auto-created "guest" account (password "guest"),
which older versions created as a side effect of guest trip planning.
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.database import create_user, get_db, init_db  # noqa: E402

DEMO_USERS = [
    {
        "id": "arjun",
        "name": "Arjun Sharma",
        "avatar": "🧑‍💼",
        "password": "arjun123",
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
        "password": "priya456",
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
        "password": "vikram789",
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


def _delete_user(conn, user_id: str) -> None:
    conn.execute("DELETE FROM trips WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM memory WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


def seed(reset: bool = False) -> None:
    init_db()
    with get_db() as conn:
        if conn.execute("SELECT 1 FROM users WHERE id = 'guest'").fetchone():
            _delete_user(conn, "guest")
            print("removed legacy 'guest' account")
        if reset:
            for user in DEMO_USERS:
                _delete_user(conn, user["id"])

    for user in DEMO_USERS:
        password = os.getenv(f"DEMO_PASSWORD_{user['id'].upper()}", user["password"])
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
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reset", action="store_true", help="delete and recreate the demo users")
    seed(reset=parser.parse_args().reset)
