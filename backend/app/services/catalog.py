"""Catalog services: cities, routes, trips, terminals, destinations, seats."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.cities import normalize_city
from app.config import settings
from app.db import get_conn
from app.errors import NotFoundError, ValidationError

TZ = ZoneInfo(settings.TIMEZONE)


def _fmt_local(dt: datetime) -> str:
    """Format a timestamptz as e.g. 'Sat 29 Nov, 9:00 PM' in Asia/Karachi."""
    local = dt.astimezone(TZ)
    return local.strftime("%a %d %b, %-I:%M %p").replace(" 0", " ") if False else _fmt_local_win(local)


def _fmt_local_win(local: datetime) -> str:
    """Windows-safe formatting (no %-I)."""
    hour = local.hour % 12 or 12
    ampm = "AM" if local.hour < 12 else "PM"
    return f"{local.strftime('%a %d %b')}, {hour}:{local.strftime('%M')} {ampm}"


def _iso(dt: datetime) -> str:
    return dt.astimezone(TZ).isoformat()


def list_cities() -> list[str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT name FROM cities ORDER BY name").fetchall()
    return [r["name"] for r in rows]


def _resolve_city(name: str) -> str:
    city = normalize_city(name)
    if not city:
        raise NotFoundError(f"Unknown city: {name}")
    return city


def search_routes(from_city: str, to_city: str) -> dict:
    """Return route info with price range across upcoming trips."""
    fc = _resolve_city(from_city)
    tc = _resolve_city(to_city)

    with get_conn() as conn:
        route = conn.execute(
            """
            SELECT r.id, r.distance_km, r.duration_minutes,
                   fc.name AS from_city, tc.name AS to_city
            FROM routes r
            JOIN cities fc ON fc.id = r.from_city_id
            JOIN cities tc ON tc.id = r.to_city_id
            WHERE fc.name = %s AND tc.name = %s
            """,
            (fc, tc),
        ).fetchone()
        if not route:
            raise NotFoundError("We do not serve that route")

        price_row = conn.execute(
            """
            SELECT MIN(price_pkr) AS min_price, MAX(price_pkr) AS max_price,
                   COUNT(*) AS upcoming_trips
            FROM trips
            WHERE route_id = %s AND status = 'scheduled' AND departure_time > now()
            """,
            (route["id"],),
        ).fetchone()

        # Approximate trips per day from seed pattern using distance band
        dist = route["distance_km"]
        if dist <= 200:
            trips_per_day = 6
        elif dist <= 600:
            trips_per_day = 5
        else:
            trips_per_day = 3

    return {
        "route_id": route["id"],
        "from_city": route["from_city"],
        "to_city": route["to_city"],
        "distance_km": route["distance_km"],
        "duration_minutes": route["duration_minutes"],
        "min_price_pkr": price_row["min_price"],
        "max_price_pkr": price_row["max_price"],
        "upcoming_trips": price_row["upcoming_trips"],
        "trips_per_day": trips_per_day,
    }


def list_all_routes() -> list[dict]:
    """All routes with price range for upcoming trips."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT r.id AS route_id, fc.name AS from_city, tc.name AS to_city,
                   r.distance_km, r.duration_minutes,
                   MIN(t.price_pkr) AS min_price_pkr,
                   MAX(t.price_pkr) AS max_price_pkr
            FROM routes r
            JOIN cities fc ON fc.id = r.from_city_id
            JOIN cities tc ON tc.id = r.to_city_id
            LEFT JOIN trips t ON t.route_id = r.id
                 AND t.status = 'scheduled' AND t.departure_time > now()
            GROUP BY r.id, fc.name, tc.name, r.distance_km, r.duration_minutes
            ORDER BY fc.name, tc.name
            """
        ).fetchall()
    return [dict(r) for r in rows]


def _available_seat_count(conn, trip_id: int) -> int:
    row = conn.execute(
        """
        SELECT COUNT(*) AS n FROM seats
        WHERE trip_id = %s
          AND (
            status = 'available'
            OR (status = 'held' AND held_until < now())
          )
        """,
        (trip_id,),
    ).fetchone()
    return int(row["n"])


def _trip_row_to_dict(row: dict, available_seats: int) -> dict:
    dep = row["departure_time"]
    duration = row["duration_minutes"]
    arrival = dep + timedelta(minutes=duration)
    return {
        "trip_id": row["id"],
        "route_id": row["route_id"],
        "from_city": row["from_city"],
        "to_city": row["to_city"],
        "bus_type": row["bus_type"],
        "departure_time": _iso(dep),
        "departure_local": _fmt_local(dep),
        "arrival_time": _iso(arrival),
        "arrival_local": _fmt_local(arrival),
        "duration_minutes": duration,
        "price_pkr": row["price_pkr"],
        "available_seats": available_seats,
        "total_seats": row["total_seats"],
        "from_terminal": row["from_terminal"],
        "to_terminal": row["to_terminal"],
        "from_terminal_address": row.get("from_terminal_address"),
        "to_terminal_address": row.get("to_terminal_address"),
        "status": row["status"],
    }


def list_trips(
    from_city: str,
    to_city: str,
    trip_date: str,
    after_time: str | None = None,
) -> list[dict]:
    """Upcoming scheduled trips for a date (Asia/Karachi)."""
    fc = _resolve_city(from_city)
    tc = _resolve_city(to_city)

    try:
        d = date.fromisoformat(trip_date)
    except ValueError as e:
        raise ValidationError("date must be YYYY-MM-DD") from e

    start = datetime.combine(d, time.min, tzinfo=TZ)
    end = start + timedelta(days=1)

    earliest: datetime | None = None
    if after_time:
        try:
            hh, mm = after_time.split(":")
            earliest = datetime.combine(d, time(int(hh), int(mm)), tzinfo=TZ)
        except Exception as e:
            raise ValidationError("after_time must be HH:MM") from e

    now = datetime.now(TZ)
    effective_start = max(start, now)
    if earliest:
        effective_start = max(effective_start, earliest)

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT t.id, t.route_id, t.departure_time, t.price_pkr, t.bus_type,
                   t.total_seats, t.status, r.duration_minutes,
                   fc.name AS from_city, tc.name AS to_city,
                   ft.name AS from_terminal, tt.name AS to_terminal,
                   ft.address AS from_terminal_address, tt.address AS to_terminal_address
            FROM trips t
            JOIN routes r ON r.id = t.route_id
            JOIN cities fc ON fc.id = r.from_city_id
            JOIN cities tc ON tc.id = r.to_city_id
            JOIN terminals ft ON ft.id = t.from_terminal_id
            JOIN terminals tt ON tt.id = t.to_terminal_id
            WHERE fc.name = %s AND tc.name = %s
              AND t.status = 'scheduled'
              AND t.departure_time >= %s AND t.departure_time < %s
            ORDER BY t.departure_time
            """,
            (fc, tc, effective_start, end),
        ).fetchall()

        result = []
        for row in rows:
            avail = _available_seat_count(conn, row["id"])
            result.append(_trip_row_to_dict(dict(row), avail))
    return result


def get_trip(trip_id: int) -> dict:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT t.id, t.route_id, t.departure_time, t.price_pkr, t.bus_type,
                   t.total_seats, t.status, r.duration_minutes, r.distance_km,
                   fc.name AS from_city, tc.name AS to_city,
                   ft.name AS from_terminal, tt.name AS to_terminal,
                   ft.address AS from_terminal_address, tt.address AS to_terminal_address
            FROM trips t
            JOIN routes r ON r.id = t.route_id
            JOIN cities fc ON fc.id = r.from_city_id
            JOIN cities tc ON tc.id = r.to_city_id
            JOIN terminals ft ON ft.id = t.from_terminal_id
            JOIN terminals tt ON tt.id = t.to_terminal_id
            WHERE t.id = %s
            """,
            (trip_id,),
        ).fetchone()
        if not row:
            raise NotFoundError(f"Trip {trip_id} not found")
        avail = _available_seat_count(conn, trip_id)
        data = _trip_row_to_dict(dict(row), avail)
        data["distance_km"] = row["distance_km"]
        return data


def get_terminals(city: str) -> list[dict]:
    c = _resolve_city(city)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT t.name, t.kind, t.address, t.phone, t.notes, c.name AS city
            FROM terminals t
            JOIN cities c ON c.id = t.city_id
            WHERE c.name = %s
            ORDER BY t.kind DESC, t.name
            """,
            (c,),
        ).fetchall()
    if not rows:
        raise NotFoundError(f"No terminals found for {c}")
    return [dict(r) for r in rows]


def list_destinations(from_city: str) -> list[dict]:
    """Cities reachable directly from from_city with duration and starting price."""
    fc = _resolve_city(from_city)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT tc.name AS to_city, r.duration_minutes, r.distance_km,
                   MIN(t.price_pkr) AS starting_price_pkr,
                   COUNT(DISTINCT date_trunc('day', t.departure_time AT TIME ZONE %s)) AS days_with_trips
            FROM routes r
            JOIN cities fc ON fc.id = r.from_city_id
            JOIN cities tc ON tc.id = r.to_city_id
            LEFT JOIN trips t ON t.route_id = r.id
                 AND t.status = 'scheduled' AND t.departure_time > now()
            WHERE fc.name = %s
            GROUP BY tc.name, r.duration_minutes, r.distance_km
            ORDER BY tc.name
            """,
            (settings.TIMEZONE, fc),
        ).fetchall()

        result = []
        for r in rows:
            dist = r["distance_km"]
            if dist <= 200:
                trips_per_day = 6
            elif dist <= 600:
                trips_per_day = 5
            else:
                trips_per_day = 3
            result.append(
                {
                    "to_city": r["to_city"],
                    "duration_minutes": r["duration_minutes"],
                    "distance_km": r["distance_km"],
                    "starting_price_pkr": r["starting_price_pkr"],
                    "trips_per_day": trips_per_day,
                }
            )
    return result


def get_seats(trip_id: int) -> dict:
    """Seat statuses; expired holds reported as available."""
    with get_conn() as conn:
        trip = conn.execute("SELECT id, total_seats FROM trips WHERE id = %s", (trip_id,)).fetchone()
        if not trip:
            raise NotFoundError(f"Trip {trip_id} not found")

        rows = conn.execute(
            """
            SELECT seat_number, status, held_until
            FROM seats WHERE trip_id = %s
            ORDER BY seat_number
            """,
            (trip_id,),
        ).fetchall()

    seats = []
    available = []
    now = datetime.now(TZ)
    for r in rows:
        status = r["status"]
        if status == "held" and r["held_until"] and r["held_until"] < now:
            status = "available"
        seats.append({"seat_number": r["seat_number"], "status": status})
        if status == "available":
            available.append(r["seat_number"])

    return {
        "trip_id": trip_id,
        "total_seats": trip["total_seats"],
        "seats": seats,
        "available_seat_numbers": available,
        "available_count": len(available),
    }
