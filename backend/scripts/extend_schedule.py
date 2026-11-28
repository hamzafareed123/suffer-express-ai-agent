"""Add more routes and keep 40-seat coach trips scheduled for the next 30 days.

This additive seed preserves existing cities, schedules, bookings, and seat statuses.
Run from the backend directory with: python -m scripts.extend_schedule
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from app.config import settings
from app.db import close_pool, get_conn, open_pool
from scripts.seed import TZ, bus_types_for, departure_hours, price_for

# Additional undirected routes; each is inserted in both directions when absent.
EXTRA_CITY_PAIRS = [
    ("Rawalpindi", "Faisalabad", 290, 240),
    ("Rawalpindi", "Abbottabad", 120, 120),
    ("Peshawar", "Abbottabad", 180, 210),
    ("Peshawar", "Faisalabad", 350, 300),
    ("Peshawar", "Multan", 600, 480),
    ("Lahore", "Sukkur", 850, 720),
    ("Faisalabad", "Multan", 240, 180),
    ("Faisalabad", "Sialkot", 190, 180),
    ("Quetta", "Sukkur", 385, 420),
    ("Quetta", "Hyderabad", 760, 660),
    ("Sukkur", "Multan", 410, 360),
    ("Gujranwala", "Sialkot", 55, 75),
]


def extend_schedule() -> dict[str, int | str]:
    open_pool()
    now = datetime.now(TZ)
    first_day = now.date()
    end_day = first_day + timedelta(days=30)
    trips_added = 0
    seats_added = 0
    routes_added = 0

    try:
        with get_conn() as conn, conn.transaction():
            city_ids = {
                row["name"]: row["id"]
                for row in conn.execute("SELECT id, name FROM cities").fetchall()
            }
            terminals = conn.execute(
                "SELECT city_id, MIN(id) AS id FROM terminals WHERE kind = 'terminal' GROUP BY city_id"
            ).fetchall()
            main_terminal = {row["city_id"]: row["id"] for row in terminals}

            for city_a, city_b, distance, minutes in EXTRA_CITY_PAIRS:
                if city_a not in city_ids or city_b not in city_ids:
                    raise RuntimeError(f"Required cities are missing: {city_a}, {city_b}")
                for origin, destination in ((city_a, city_b), (city_b, city_a)):
                    inserted = conn.execute(
                        """
                        INSERT INTO routes (from_city_id, to_city_id, distance_km, duration_minutes)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (from_city_id, to_city_id) DO NOTHING
                        RETURNING id
                        """,
                        (city_ids[origin], city_ids[destination], distance, minutes),
                    ).fetchone()
                    routes_added += int(inserted is not None)

            routes = conn.execute(
                """
                SELECT r.id, r.distance_km, r.from_city_id, r.to_city_id
                FROM routes r
                ORDER BY r.id
                """
            ).fetchall()
            existing = {
                (row["route_id"], row["departure_time"])
                for row in conn.execute(
                    """
                    SELECT route_id, departure_time FROM trips
                    WHERE departure_time >= %s AND departure_time < %s
                    """,
                    (
                        datetime.combine(first_day, time.min, tzinfo=TZ),
                        datetime.combine(end_day, time.min, tzinfo=TZ),
                    ),
                ).fetchall()
            }

            trip_rows = []
            for route in routes:
                origin_city = next(name for name, city_id in city_ids.items() if city_id == route["from_city_id"])
                destination_city = next(name for name, city_id in city_ids.items() if city_id == route["to_city_id"])
                if route["from_city_id"] not in main_terminal or route["to_city_id"] not in main_terminal:
                    raise RuntimeError(f"A main terminal is missing for {origin_city} or {destination_city}")

                hours = departure_hours(route["distance_km"])
                bus_types = bus_types_for(route["distance_km"], len(hours))
                for day_offset in range(30):
                    service_day = first_day + timedelta(days=day_offset)
                    for hour, bus_type in zip(hours, bus_types):
                        departure = datetime.combine(service_day, time(hour, 0), tzinfo=TZ)
                        key = (route["id"], departure)
                        if departure <= now or key in existing:
                            continue
                        existing.add(key)
                        trip_rows.append(
                            (
                                route["id"],
                                main_terminal[route["from_city_id"]],
                                main_terminal[route["to_city_id"]],
                                departure,
                                price_for(route["distance_km"], bus_type),
                                bus_type,
                                40,
                                "scheduled",
                            )
                        )

            if trip_rows:
                with conn.cursor() as cursor:
                    cursor.executemany(
                        """
                        INSERT INTO trips (
                            route_id, from_terminal_id, to_terminal_id, departure_time,
                            price_pkr, bus_type, total_seats, status
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        trip_rows,
                    )
                trips_added = len(trip_rows)

            trips_without_seats = conn.execute(
                """
                SELECT t.id, t.total_seats FROM trips t
                WHERE t.departure_time >= %s AND t.departure_time < %s
                  AND t.status = 'scheduled'
                  AND NOT EXISTS (SELECT 1 FROM seats s WHERE s.trip_id = t.id)
                """,
                (
                    datetime.combine(first_day, time.min, tzinfo=TZ),
                    datetime.combine(end_day, time.min, tzinfo=TZ),
                ),
            ).fetchall()
            seat_rows = [
                (trip["id"], seat_number, "available")
                for trip in trips_without_seats
                for seat_number in range(1, trip["total_seats"] + 1)
            ]
            if seat_rows:
                with conn.cursor() as cursor:
                    cursor.executemany(
                        "INSERT INTO seats (trip_id, seat_number, status) VALUES (%s, %s, %s)",
                        seat_rows,
                    )
                seats_added = len(seat_rows)

            trip_count = conn.execute(
                """
                SELECT COUNT(*) AS n FROM trips
                WHERE departure_time >= %s AND departure_time < %s AND status = 'scheduled'
                """,
                (
                    datetime.combine(first_day, time.min, tzinfo=TZ),
                    datetime.combine(end_day, time.min, tzinfo=TZ),
                ),
            ).fetchone()["n"]
            route_count = conn.execute("SELECT COUNT(*) AS n FROM routes").fetchone()["n"]

        result = {
            "date_range": f"{first_day.isoformat()} through {(end_day - timedelta(days=1)).isoformat()}",
            "routes_added": routes_added,
            "total_routes": route_count,
            "trips_added": trips_added,
            "scheduled_trips_in_range": trip_count,
            "available_seats_added": seats_added,
        }
        for name, value in result.items():
            print(f"{name}: {value}")
        return result
    finally:
        close_pool()


if __name__ == "__main__":
    extend_schedule()
