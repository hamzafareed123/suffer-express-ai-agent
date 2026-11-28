"""Concurrency tests for atomic seat holds."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

from app.config import settings
from app.db import get_conn
from app.errors import SeatUnavailableError
from app.services import booking

TZ = ZoneInfo(settings.TIMEZONE)


def _seed_trip():
    with get_conn() as conn:
        a = conn.execute("INSERT INTO cities (name) VALUES ('Karachi') RETURNING id").fetchone()["id"]
        b = conn.execute("INSERT INTO cities (name) VALUES ('Multan') RETURNING id").fetchone()["id"]
        ft = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s,'KA','terminal','x') RETURNING id",
            (a,),
        ).fetchone()["id"]
        tt = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s,'MB','terminal','y') RETURNING id",
            (b,),
        ).fetchone()["id"]
        route = conn.execute(
            "INSERT INTO routes (from_city_id, to_city_id, distance_km, duration_minutes) VALUES (%s,%s,880,720) RETURNING id",
            (a, b),
        ).fetchone()["id"]
        dep = datetime.combine(datetime.now(TZ).date() + timedelta(days=2), time(19, 0), tzinfo=TZ)
        tid = conn.execute(
            """
            INSERT INTO trips (route_id, from_terminal_id, to_terminal_id, departure_time, price_pkr, bus_type)
            VALUES (%s,%s,%s,%s,5000,'Executive') RETURNING id
            """,
            (route, ft, tt, dep),
        ).fetchone()["id"]
        for n in range(1, 41):
            conn.execute(
                "INSERT INTO seats (trip_id, seat_number, status) VALUES (%s,%s,'available')",
                (tid, n),
            )
        conn.commit()
        return tid


def test_ten_threads_one_seat():
    tid = _seed_trip()

    def try_hold(i: int):
        try:
            booking.hold_seats(tid, [10], f"holder-{i}")
            return "ok"
        except SeatUnavailableError:
            return "fail"

    with ThreadPoolExecutor(max_workers=10) as ex:
        results = list(ex.map(try_hold, range(10)))

    assert results.count("ok") == 1
    assert results.count("fail") == 9


def test_overlapping_multi_seat():
    tid = _seed_trip()

    def hold_ab():
        try:
            booking.hold_seats(tid, [1, 2], "pair-a")
            return "a"
        except SeatUnavailableError:
            return None

    def hold_bc():
        try:
            booking.hold_seats(tid, [2, 3], "pair-b")
            return "b"
        except SeatUnavailableError:
            return None

    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(hold_ab), ex.submit(hold_bc)]
        winners = [f.result() for f in as_completed(futs)]

    successes = [w for w in winners if w]
    assert len(successes) == 1

    # Loser must hold nothing
    with get_conn() as conn:
        held = conn.execute(
            "SELECT seat_number, held_by FROM seats WHERE trip_id=%s AND status='held' ORDER BY seat_number",
            (tid,),
        ).fetchall()
    assert len(held) == 2
    holders = {r["held_by"] for r in held}
    assert len(holders) == 1
