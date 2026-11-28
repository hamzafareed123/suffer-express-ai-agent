"""Booking hold / confirm / release tests."""

from __future__ import annotations

from datetime import datetime, timedelta, time, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException

from app.config import settings
from app.db import get_conn
from app.errors import HoldExpiredError, SeatUnavailableError, ValidationError
from app.services import booking, catalog
from app.services import payments

TZ = ZoneInfo(settings.TIMEZONE)


def _seed_trip():
    with get_conn() as conn:
        a = conn.execute("INSERT INTO cities (name) VALUES ('Islamabad') RETURNING id").fetchone()["id"]
        b = conn.execute("INSERT INTO cities (name) VALUES ('Lahore') RETURNING id").fetchone()["id"]
        ft = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s,'A','terminal','x') RETURNING id",
            (a,),
        ).fetchone()["id"]
        tt = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s,'B','terminal','y') RETURNING id",
            (b,),
        ).fetchone()["id"]
        route = conn.execute(
            "INSERT INTO routes (from_city_id, to_city_id, distance_km, duration_minutes) VALUES (%s,%s,380,270) RETURNING id",
            (a, b),
        ).fetchone()["id"]
        dep = datetime.combine(datetime.now(TZ).date() + timedelta(days=1), time(18, 0), tzinfo=TZ)
        tid = conn.execute(
            """
            INSERT INTO trips (route_id, from_terminal_id, to_terminal_id, departure_time, price_pkr, bus_type)
            VALUES (%s,%s,%s,%s,2000,'Business') RETURNING id
            """,
            (route, ft, tt, dep),
        ).fetchone()["id"]
        for n in range(1, 41):
            status = "booked" if n == 1 else "available"
            conn.execute(
                "INSERT INTO seats (trip_id, seat_number, status) VALUES (%s,%s,%s)",
                (tid, n, status),
            )
        conn.commit()
        return tid


def test_hold_confirm_release_flow():
    tid = _seed_trip()
    held = booking.hold_seats(tid, [2, 3], "sess-a")
    assert held["total_price_pkr"] == 4000
    assert set(held["seats"]) == {2, 3}

    # Re-hold by same holder is idempotent
    held2 = booking.hold_seats(tid, [2, 3], "sess-a")
    assert set(held2["seats"]) == {2, 3}

    conf = booking.confirm_booking(tid, [2, 3], "sess-a", "Hamza Fareed", "03001234567", "hamza@example.com")
    assert conf["booking_code"].startswith("SAF-")
    assert conf["status"] == "confirmed"
    assert conf["passenger_email"] == "hamza@example.com"
    assert conf["confirmation_email_status"] == "pending_configuration"
    assert conf["payment_status"] == "pay_at_terminal"
    with get_conn() as conn:
        outbox = conn.execute(
            "SELECT recipient, status FROM email_outbox WHERE booking_id = %s",
            (conf["booking_id"],),
        ).fetchone()
    assert outbox == {"recipient": "hamza@example.com", "status": "pending"}

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO payments (booking_id, tracker_token, amount_minor, checkout_url, expires_at)
            VALUES (%s, 'track-test-1', 400000, 'https://checkout.example.test', %s)
            """,
            (conf["booking_id"], datetime.now(timezone.utc) + timedelta(minutes=30)),
        )
        conn.commit()
    event = {
        "token": "evt-test-1",
        "type": "payment.succeeded",
        "data": {"tracker": "track-test-1", "state": "TRACKER_ENDED", "amount": 400000, "currency": "PKR"},
    }
    incomplete = {**event, "token": "evt-incomplete", "data": {**event["data"], "state": "TRACKER_STARTED"}}
    with pytest.raises(HTTPException) as exc:
        payments.handle_webhook(incomplete)
    assert exc.value.status_code == 400
    assert payments.handle_webhook(event) == {"received": True, "processed": True}
    assert payments.handle_webhook(event) == {"received": True, "duplicate": True}
    assert booking.get_booking(conf["booking_code"])["payment_status"] == "paid"
    seats = catalog.get_seats(tid)
    booked = {s["seat_number"] for s in seats["seats"] if s["status"] == "booked"}
    assert {2, 3}.issubset(booked)


def test_demo_payment_is_simulated_and_does_not_count_as_provider_revenue(monkeypatch):
    tid = _seed_trip()
    booking.hold_seats(tid, [5], "sess-demo")
    conf = booking.confirm_booking(tid, [5], "sess-demo", "Demo Rider", "03001234567", "demo@example.com")
    monkeypatch.setattr(settings, "DEMO_PAYMENTS_ENABLED", True)
    monkeypatch.setattr(settings, "SAFEPAY_ENV", "sandbox")

    result = payments.create_demo_payment(conf["booking_code"])
    assert result["simulated"] is True
    assert result["payment_status"] == "paid"
    saved = booking.get_booking(conf["booking_code"])
    assert saved["payment_status"] == "paid"
    assert saved["payment_provider"] == "demo"
    assert booking.admin_stats()["revenue_pkr"] == 0
    with get_conn() as conn:
        row = conn.execute("SELECT provider, status FROM payments WHERE booking_id = %s", (conf["booking_id"],)).fetchone()
    assert row == {"provider": "demo", "status": "paid"}


def test_cancel_booking_releases_booked_seats():
    tid = _seed_trip()
    booking.hold_seats(tid, [8, 9], "sess-cancel")
    confirmed = booking.confirm_booking(tid, [8, 9], "sess-cancel", "Cancel Rider", "03001234567")

    cancelled = booking.cancel_booking(confirmed["booking_code"])

    assert cancelled["status"] == "cancelled"
    seats = catalog.get_seats(tid)["seats"]
    released = {seat["seat_number"] for seat in seats if seat["status"] == "available"}
    assert {8, 9}.issubset(released)


def test_stripe_test_checkout_and_signed_webhook(monkeypatch):
    tid = _seed_trip()
    booking.hold_seats(tid, [6], "sess-stripe")
    conf = booking.confirm_booking(tid, [6], "sess-stripe", "Stripe Rider", "03001234567", "stripe@example.com")
    monkeypatch.setattr(settings, "PAYMENT_PROVIDER", "stripe")
    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "sk_test_example")
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_example")

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"id": "cs_test_demo_123", "url": "https://checkout.stripe.test/session"}

    class RejectedResponse:
        def raise_for_status(self):
            request = payments.httpx.Request("POST", "https://api.stripe.com/v1/checkout/sessions")
            response = payments.httpx.Response(
                401,
                json={"error": {"code": "invalid_api_key", "param": "authorization"}},
                request=request,
            )
            raise payments.httpx.HTTPStatusError("unauthorized", request=request, response=response)

        def json(self):
            raise AssertionError("Rejected response should not be decoded as a checkout session")

    class BadCurrencyResponse:
        def raise_for_status(self):
            request = payments.httpx.Request("POST", "https://api.stripe.com/v1/checkout/sessions")
            response = payments.httpx.Response(
                400,
                json={"error": {
                    "type": "invalid_request_error",
                    "param": "line_items[0][price_data][currency]",
                    "message": "Currency is not supported",
                }},
                request=request,
            )
            raise payments.httpx.HTTPStatusError("bad request", request=request, response=response)

        def json(self):
            raise AssertionError("Rejected response should not be decoded as a checkout session")

    def fake_post(url, *, data, auth, timeout):
        assert url == "https://api.stripe.com/v1/checkout/sessions"
        assert data["line_items[0][price_data][currency]"] == "pkr"
        assert data["line_items[0][price_data][unit_amount]"] == "200000"
        assert auth == ("sk_test_example", "")
        return FakeResponse()

    monkeypatch.setattr(payments.httpx, "post", lambda *args, **kwargs: RejectedResponse())
    with pytest.raises(HTTPException, match="Stripe rejected the test key"):
        payments.create_checkout(conf["booking_code"])
    monkeypatch.setattr(payments.httpx, "post", lambda *args, **kwargs: BadCurrencyResponse())
    with pytest.raises(HTTPException, match=r"Stripe error \(invalid_request_error\): Currency is not supported"):
        payments.create_checkout(conf["booking_code"])
    monkeypatch.setattr(payments.httpx, "post", fake_post)
    checkout = payments.create_checkout(conf["booking_code"])
    assert checkout["payment_provider"] == "stripe"
    assert checkout["checkout_url"] == "https://checkout.stripe.test/session"

    event = {
        "id": "evt_stripe_test_1",
        "type": "checkout.session.completed",
        "livemode": False,
        "data": {"object": {
            "id": "cs_test_demo_123",
            "payment_status": "paid",
            "amount_total": 200000,
            "currency": "pkr",
            "client_reference_id": conf["booking_code"],
            "metadata": {"booking_code": conf["booking_code"]},
        }},
    }
    assert payments.handle_stripe_webhook(event) == {"received": True, "processed": True}
    assert payments.handle_stripe_webhook(event) == {"received": True, "duplicate": True}
    saved = booking.get_booking(conf["booking_code"])
    assert saved["payment_status"] == "paid"
    assert saved["payment_provider"] == "stripe_test"


def test_hold_booked_seat_fails_no_partial():
    tid = _seed_trip()
    with pytest.raises(SeatUnavailableError):
        booking.hold_seats(tid, [1, 2], "sess-b")
    seats = catalog.get_seats(tid)
    # seat 2 must still be available (no partial hold)
    s2 = next(s for s in seats["seats"] if s["seat_number"] == 2)
    assert s2["status"] == "available"


def test_hold_expiry_and_confirm_requires_hold():
    tid = _seed_trip()
    booking.hold_seats(tid, [4], "sess-c")
    with get_conn() as conn:
        conn.execute(
            "UPDATE seats SET held_until = now() - interval '1 minute' WHERE trip_id=%s AND seat_number=4",
            (tid,),
        )
        conn.commit()

    with pytest.raises(HoldExpiredError):
        booking.confirm_booking(tid, [4], "sess-c", "Ali Khan", "03009999999", "ali@example.com")

    # Expired hold becomes available via hold_seats cleanup
    held = booking.hold_seats(tid, [4], "sess-d")
    assert held["seats"] == [4]


def test_max_seats_and_phone_validation():
    tid = _seed_trip()
    with pytest.raises(ValidationError):
        booking.hold_seats(tid, [2, 3, 4, 5, 6], "sess-e")
    booking.hold_seats(tid, [5], "sess-e")
    with pytest.raises(ValidationError):
        booking.confirm_booking(tid, [5], "sess-e", "A", "03001234567", "bad@example.com")
    with pytest.raises(ValidationError):
        booking.confirm_booking(tid, [5], "sess-e", "Valid Name", "12345", "valid@example.com")


def test_release():
    tid = _seed_trip()
    booking.hold_seats(tid, [6, 7], "sess-f")
    out = booking.release_seats(tid, [6, 7], "sess-f")
    assert set(out["released"]) == {6, 7}
    # idempotent
    out2 = booking.release_seats(tid, [6, 7], "sess-f")
    assert out2["released"] == []
