"""
Idempotent seed script: truncate and reinsert mock data.

Run: python -m scripts.seed
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta, time
from zoneinfo import ZoneInfo

from app.config import settings
from app.db import close_pool, get_conn, open_pool

TZ = ZoneInfo(settings.TIMEZONE)
RNG = random.Random(42)

CITIES = [
    "Islamabad",
    "Rawalpindi",
    "Lahore",
    "Karachi",
    "Peshawar",
    "Multan",
    "Faisalabad",
    "Quetta",
    "Hyderabad",
    "Sialkot",
    "Gujranwala",
    "Sukkur",
    "Bahawalpur",
    "Abbottabad",
    "Muzaffarabad",
    "Mirpur",
]

TERMINALS = [
    # city, name, kind, address, phone, notes
    ("Islamabad", "Faizabad Terminal", "terminal", "Faizabad Interchange, Islamabad", "051-0000000", "Arrive 30 min early"),
    ("Islamabad", "Zero Point Pickup", "pickup_point", "Zero Point, Islamabad", "051-0000001", "Pickup point"),
    ("Rawalpindi", "Pir Wadhai Terminal", "terminal", "Pir Wadhai Morh, Rawalpindi", "051-0000010", "Arrive 30 min early"),
    ("Lahore", "Thokar Niaz Baig Terminal", "terminal", "Multan Road, Thokar Niaz Baig, Lahore", "042-0000000", "Parking available"),
    ("Lahore", "Kalma Chowk Pickup", "pickup_point", "Kalma Chowk, Lahore", "042-0000001", "Pickup point"),
    ("Karachi", "Sohrab Goth Terminal", "terminal", "Sohrab Goth, Karachi", "021-0000000", "Arrive 45 min early"),
    ("Karachi", "Gulshan-e-Iqbal Pickup", "pickup_point", "Gulshan-e-Iqbal, Karachi", "021-0000001", "Pickup point"),
    ("Peshawar", "Peshawar Main Terminal", "terminal", "GT Road, Peshawar", "091-0000000", "Arrive 30 min early"),
    ("Multan", "Multan Main Terminal", "terminal", "Near Vehari Chowk, Multan", "061-0000000", "Arrive 30 min early"),
    ("Faisalabad", "Faisalabad Main Terminal", "terminal", "Sargodha Road, Faisalabad", "041-0000000", "Arrive 30 min early"),
    ("Quetta", "Quetta Main Terminal", "terminal", "Sariab Road, Quetta", "081-0000000", "Arrive 45 min early"),
    ("Hyderabad", "Hyderabad Terminal", "terminal", "Auto Bhan Road, Hyderabad", "022-0000000", "Arrive 30 min early"),
    ("Sialkot", "Sialkot Terminal", "terminal", "Kashmir Road, Sialkot", "052-0000000", "Arrive 30 min early"),
    ("Gujranwala", "Gujranwala Terminal", "terminal", "GT Road, Gujranwala", "055-0000000", "Arrive 30 min early"),
    ("Sukkur", "Sukkur Terminal", "terminal", "National Highway, Sukkur", "071-0000000", "Arrive 30 min early"),
    ("Bahawalpur", "Bahawalpur Terminal", "terminal", "Multan Road, Bahawalpur", "062-0000000", "Arrive 30 min early"),
    ("Abbottabad", "Abbottabad Terminal", "terminal", "Mansehra Road, Abbottabad", "0992-000000", "Arrive 30 min early"),
    ("Muzaffarabad", "Muzaffarabad Terminal", "terminal", "Kohala Road, Muzaffarabad (AJK)", "05822-00000", "Arrive 30 min early"),
    ("Mirpur", "Mirpur Terminal", "terminal", "Kotli Road, Mirpur (AJK)", "05827-00000", "Arrive 30 min early"),
]

# Undirected city pairs: (city_a, city_b, km, duration_minutes)
CITY_PAIRS = [
    ("Islamabad", "Lahore", 380, 270),
    ("Islamabad", "Peshawar", 180, 150),
    ("Islamabad", "Karachi", 1450, 1200),
    ("Islamabad", "Multan", 550, 390),
    ("Islamabad", "Faisalabad", 300, 225),
    ("Islamabad", "Gujranwala", 235, 180),
    ("Islamabad", "Sialkot", 330, 270),
    ("Islamabad", "Abbottabad", 120, 150),
    ("Islamabad", "Muzaffarabad", 140, 210),
    ("Islamabad", "Mirpur", 120, 165),
    ("Rawalpindi", "Lahore", 370, 260),
    ("Rawalpindi", "Peshawar", 175, 150),
    ("Rawalpindi", "Muzaffarabad", 135, 210),
    ("Rawalpindi", "Mirpur", 115, 165),
    ("Lahore", "Karachi", 1210, 960),
    ("Lahore", "Multan", 340, 270),
    ("Lahore", "Faisalabad", 130, 120),
    ("Lahore", "Sialkot", 125, 150),
    ("Lahore", "Gujranwala", 70, 90),
    ("Lahore", "Peshawar", 500, 390),
    ("Lahore", "Bahawalpur", 400, 300),
    ("Karachi", "Hyderabad", 165, 150),
    ("Karachi", "Sukkur", 470, 390),
    ("Karachi", "Quetta", 690, 600),
    ("Karachi", "Multan", 880, 720),
    ("Multan", "Bahawalpur", 100, 105),
]


def company_info_rows() -> list[tuple[str, str, str]]:
    name = settings.COMPANY_NAME
    phone = settings.COMPANY_PHONE
    wa = settings.COMPANY_WHATSAPP
    email = settings.COMPANY_EMAIL
    return [
        (
            "about",
            f"About {name}",
            f"{name} is an intercity bus service connecting major cities across Pakistan "
            "with Executive, Business and Standard coaches.",
        ),
        (
            "luggage",
            "Luggage policy",
            "One bag up to 20 kg is free per passenger, plus hand luggage. "
            "Extra luggage is charged at the counter.",
        ),
        (
            "refund",
            "Refund policy",
            "Free cancellation up to 6 hours before departure (full refund). "
            "Within 6 hours: 50 percent refund. No refund after departure.",
        ),
        (
            "boarding",
            "Boarding instructions",
            "Arrive 30 minutes before departure (45 minutes for Karachi and Quetta departures). "
            "Carry your CNIC and booking code.",
        ),
        (
            "children",
            "Children policy",
            "Children under 3 travel free on a parent's lap. "
            "Children aged 3 and above need their own seat.",
        ),
        (
            "payment",
            "Payment",
            "Pay online through the secure booking-page checkout in test mode (no real money is charged), "
            "or pay at the terminal counter before boarding.",
        ),
        (
            "facilities",
            "Facilities",
            "Executive: reclining seats, USB charging, snack, Wi-Fi. "
            "Business: reclining seats and charging. Standard: regular seats.",
        ),
        (
            "contact",
            "Contact",
            f"Helpline {phone}, WhatsApp {wa}, email {email}.",
        ),
    ]


def price_for(distance_km: int, bus_type: str) -> int:
    if distance_km <= 200:
        rate = 7.5
    elif distance_km <= 600:
        rate = 6.5
    else:
        rate = 5.0
    standard = distance_km * rate
    if bus_type == "Business":
        standard *= 1.2
    elif bus_type == "Executive":
        standard *= 1.4
    rounded = int(round(standard / 50.0) * 50)
    return max(500, rounded)


def departure_hours(distance_km: int) -> list[int]:
    if distance_km <= 200:
        return [6, 9, 12, 15, 18, 21]
    if distance_km <= 600:
        return [7, 11, 15, 19, 22]
    return [15, 19, 21]


def bus_types_for(distance_km: int, n: int) -> list[str]:
    if distance_km > 600:
        cycle = ["Business", "Executive"]
    else:
        cycle = ["Standard", "Business", "Executive"]
    return [cycle[i % len(cycle)] for i in range(n)]


def seed() -> None:
    open_pool()
    now = datetime.now(TZ)
    today = now.date()

    with get_conn() as conn:
        with conn.transaction():
            conn.execute(
                """
                TRUNCATE payment_webhook_events, payments, email_outbox, seats, bookings, trips, routes, terminals, company_info, cities
                RESTART IDENTITY CASCADE
                """
            )

            # Cities
            city_ids: dict[str, int] = {}
            for name in CITIES:
                row = conn.execute(
                    "INSERT INTO cities (name) VALUES (%s) RETURNING id",
                    (name,),
                ).fetchone()
                city_ids[name] = row["id"]

            # Company info
            for topic, title, content in company_info_rows():
                conn.execute(
                    "INSERT INTO company_info (topic, title, content) VALUES (%s, %s, %s)",
                    (topic, title, content),
                )

            # Terminals
            terminal_ids: dict[tuple[str, str], int] = {}
            main_terminal: dict[str, int] = {}
            for city, name, kind, address, phone, notes in TERMINALS:
                row = conn.execute(
                    """
                    INSERT INTO terminals (city_id, name, kind, address, phone, notes)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (city_ids[city], name, kind, address, phone, notes),
                ).fetchone()
                terminal_ids[(city, name)] = row["id"]
                if kind == "terminal":
                    main_terminal[city] = row["id"]

            # Routes (both directions)
            route_rows: list[dict] = []
            for a, b, km, mins in CITY_PAIRS:
                for frm, to in ((a, b), (b, a)):
                    row = conn.execute(
                        """
                        INSERT INTO routes (from_city_id, to_city_id, distance_km, duration_minutes)
                        VALUES (%s, %s, %s, %s)
                        RETURNING id, distance_km
                        """,
                        (city_ids[frm], city_ids[to], km, mins),
                    ).fetchone()
                    route_rows.append(
                        {
                            "id": row["id"],
                            "from_city": frm,
                            "to_city": to,
                            "distance_km": km,
                            "duration_minutes": mins,
                        }
                    )

            # Trips for next 7 days
            trip_inserts: list[tuple] = []
            for route in route_rows:
                hours = departure_hours(route["distance_km"])
                types = bus_types_for(route["distance_km"], len(hours))
                for day_offset in range(7):
                    day = today + timedelta(days=day_offset)
                    for hour, bus_type in zip(hours, types):
                        dep = datetime.combine(day, time(hour, 0), tzinfo=TZ)
                        if dep <= now:
                            continue
                        price = price_for(route["distance_km"], bus_type)
                        trip_inserts.append(
                            (
                                route["id"],
                                main_terminal[route["from_city"]],
                                main_terminal[route["to_city"]],
                                dep,
                                price,
                                bus_type,
                                40,
                                "scheduled",
                            )
                        )

            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO trips (
                        route_id, from_terminal_id, to_terminal_id,
                        departure_time, price_pkr, bus_type, total_seats, status
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    trip_inserts,
                )
            trip_ids = [
                r["id"]
                for r in conn.execute("SELECT id FROM trips ORDER BY id").fetchall()
            ]

            # Seats: 40 per trip; pre-book 25-40% randomly (no booking rows)
            seat_rows: list[tuple] = []
            for tid in trip_ids:
                pct = RNG.uniform(0.25, 0.40)
                booked_count = int(40 * pct)
                booked_set = set(RNG.sample(range(1, 41), booked_count))
                for n in range(1, 41):
                    status = "booked" if n in booked_set else "available"
                    seat_rows.append((tid, n, status, None, None, None))

            with conn.cursor() as cur:
                cur.executemany(
                    """
                    INSERT INTO seats (trip_id, seat_number, status, held_by, held_until, booking_id)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    seat_rows,
                )

            counts = {
                "cities": conn.execute("SELECT COUNT(*) AS n FROM cities").fetchone()["n"],
                "terminals": conn.execute("SELECT COUNT(*) AS n FROM terminals").fetchone()["n"],
                "routes": conn.execute("SELECT COUNT(*) AS n FROM routes").fetchone()["n"],
                "trips": conn.execute("SELECT COUNT(*) AS n FROM trips").fetchone()["n"],
                "seats": conn.execute("SELECT COUNT(*) AS n FROM seats").fetchone()["n"],
                "company_info": conn.execute("SELECT COUNT(*) AS n FROM company_info").fetchone()["n"],
            }

    print("Seed complete:")
    for k, v in counts.items():
        print(f"  {k}: {v}")
    close_pool()


if __name__ == "__main__":
    seed()
