"""Catalog and city normalisation tests."""

from __future__ import annotations

from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from app.cities import normalize_city
from app.config import settings
from app.db import get_conn
from app.errors import NotFoundError
from app.services import catalog, company
import pytest

TZ = ZoneInfo(settings.TIMEZONE)


def _seed_minimal():
    with get_conn() as conn:
        isb = conn.execute("INSERT INTO cities (name) VALUES ('Islamabad') RETURNING id").fetchone()["id"]
        lhr = conn.execute("INSERT INTO cities (name) VALUES ('Lahore') RETURNING id").fetchone()["id"]
        gwa = conn.execute("INSERT INTO cities (name) VALUES ('Gujranwala') RETURNING id").fetchone()["id"]
        abd = conn.execute("INSERT INTO cities (name) VALUES ('Abbottabad') RETURNING id").fetchone()["id"]
        fsd = conn.execute("INSERT INTO cities (name) VALUES ('Faisalabad') RETURNING id").fetchone()["id"]

        ft = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s, 'ISB Term', 'terminal', 'A') RETURNING id",
            (isb,),
        ).fetchone()["id"]
        tt = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s, 'LHR Term', 'terminal', 'B') RETURNING id",
            (lhr,),
        ).fetchone()["id"]
        conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s, 'ISB Pickup', 'pickup_point', 'C')",
            (isb,),
        )
        route = conn.execute(
            "INSERT INTO routes (from_city_id, to_city_id, distance_km, duration_minutes) VALUES (%s,%s,380,270) RETURNING id",
            (isb, lhr),
        ).fetchone()["id"]

        tomorrow = datetime.now(TZ).date() + timedelta(days=1)
        dep = datetime.combine(tomorrow, time(9, 0), tzinfo=TZ)
        dep2 = datetime.combine(tomorrow, time(21, 0), tzinfo=TZ)
        t1 = conn.execute(
            """
            INSERT INTO trips (route_id, from_terminal_id, to_terminal_id, departure_time, price_pkr, bus_type, total_seats)
            VALUES (%s,%s,%s,%s,2450,'Standard',40) RETURNING id
            """,
            (route, ft, tt, dep),
        ).fetchone()["id"]
        t2 = conn.execute(
            """
            INSERT INTO trips (route_id, from_terminal_id, to_terminal_id, departure_time, price_pkr, bus_type, total_seats)
            VALUES (%s,%s,%s,%s,3450,'Executive',40) RETURNING id
            """,
            (route, ft, tt, dep2),
        ).fetchone()["id"]
        for tid in (t1, t2):
            for n in range(1, 41):
                conn.execute(
                    "INSERT INTO seats (trip_id, seat_number, status) VALUES (%s,%s,'available')",
                    (tid, n),
                )
        conn.execute(
            "INSERT INTO company_info (topic, title, content) VALUES ('luggage','Luggage','20kg free')"
        )
        conn.commit()
        return tomorrow.isoformat(), t1


def test_city_aliases_and_fuzzy():
    assert normalize_city("isb") == "Islamabad"
    assert normalize_city("pindi") == "Rawalpindi"
    assert normalize_city("lyallpur") == "Faisalabad"
    assert normalize_city("Gujrawala") == "Gujranwala"
    assert normalize_city("Abbotabad") == "Abbottabad"
    assert normalize_city("NotACity") is None


def test_search_routes_and_trips():
    day, _ = _seed_minimal()
    route = catalog.search_routes("isb", "Lahore")
    assert route["distance_km"] == 380
    assert route["min_price_pkr"] == 2450

    with pytest.raises(NotFoundError):
        catalog.search_routes("Islamabad", "Quetta")

    trips = catalog.list_trips("Islamabad", "Lahore", day)
    assert len(trips) == 2
    assert trips[0]["departure_local"]
    times = [t["departure_time"] for t in trips]
    assert times == sorted(times)


def test_terminals_destinations_company():
    _seed_minimal()
    terms = catalog.get_terminals("Islamabad")
    assert len(terms) == 2
    dests = catalog.list_destinations("Islamabad")
    assert any(d["to_city"] == "Lahore" for d in dests)
    info = company.get_company_info("luggage")
    assert "20kg" in info["content"]
