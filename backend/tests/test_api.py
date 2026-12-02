"""End-to-end REST flow via FastAPI TestClient."""

from __future__ import annotations

from datetime import datetime, timedelta, time
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db import get_conn, open_pool

TZ = ZoneInfo(settings.TIMEZONE)


@pytest.fixture
def client():
    # Avoid agent init requiring Gemini during API tests
    import app.main as main_mod

    @pytest.fixture
    def _noop():
        pass

    # Patch lifespan agent init by setting graph skip — open pool for test DB
    open_pool(settings.TEST_DATABASE_URL)

    with get_conn() as conn:
        a = conn.execute("INSERT INTO cities (name) VALUES ('Peshawar') RETURNING id").fetchone()["id"]
        b = conn.execute("INSERT INTO cities (name) VALUES ('Islamabad') RETURNING id").fetchone()["id"]
        ft = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s,'P','terminal','x') RETURNING id",
            (a,),
        ).fetchone()["id"]
        tt = conn.execute(
            "INSERT INTO terminals (city_id, name, kind, address) VALUES (%s,'I','terminal','y') RETURNING id",
            (b,),
        ).fetchone()["id"]
        route = conn.execute(
            "INSERT INTO routes (from_city_id, to_city_id, distance_km, duration_minutes) VALUES (%s,%s,180,150) RETURNING id",
            (a, b),
        ).fetchone()["id"]
        dep = datetime.combine(datetime.now(TZ).date() + timedelta(days=1), time(11, 0), tzinfo=TZ)
        tid = conn.execute(
            """
            INSERT INTO trips (route_id, from_terminal_id, to_terminal_id, departure_time, price_pkr, bus_type)
            VALUES (%s,%s,%s,%s,1600,'Business') RETURNING id
            """,
            (route, ft, tt, dep),
        ).fetchone()["id"]
        for n in range(1, 41):
            conn.execute(
                "INSERT INTO seats (trip_id, seat_number, status) VALUES (%s,%s,'available')",
                (tid, n),
            )
        conn.execute(
            "INSERT INTO company_info (topic, title, content) VALUES ('about','About','Demo')"
        )
        conn.commit()

    # Disable agent startup side effects for TestClient
    from contextlib import asynccontextmanager
    from fastapi import FastAPI
    from app.api import admin, bookings, public, internal, chat, payments, receipts
    from app.errors import DomainError, HoldExpiredError, NotFoundError, SeatUnavailableError, ValidationError
    from fastapi.responses import JSONResponse
    from fastapi import Request
    from pathlib import Path
    app = FastAPI()

    @app.exception_handler(DomainError)
    async def domain_error_handler(_request: Request, exc: DomainError):
        status = 400
        if isinstance(exc, NotFoundError):
            status = 404
        elif isinstance(exc, SeatUnavailableError):
            status = 409
        elif isinstance(exc, HoldExpiredError):
            status = 410
        elif isinstance(exc, ValidationError):
            status = 422
        return JSONResponse(status_code=status, content={"error": exc.code, "message": exc.message})

    app.include_router(public.router)
    app.include_router(bookings.router)
    app.include_router(admin.router)
    app.include_router(internal.router)
    app.include_router(chat.router)
    app.include_router(payments.router)
    app.include_router(receipts.router)
    Path(settings.RECEIPTS_DIR).mkdir(parents=True, exist_ok=True)

    with TestClient(app) as c:
        c.trip_id = tid  # type: ignore[attr-defined]
        yield c


def test_admin_session_login_and_logout(client: TestClient, monkeypatch):
    from app.security import hash_admin_password

    monkeypatch.setattr(settings, "ADMIN_USERNAME", "tester")
    monkeypatch.setattr(settings, "ADMIN_PASSWORD_HASH", hash_admin_password("correct horse"))
    monkeypatch.setattr(settings, "ADMIN_SESSION_SECRET", "x" * 40)
    monkeypatch.setattr(settings, "ADMIN_SESSION_COOKIE_SECURE", False)

    assert client.get("/api/admin/bookings").status_code == 401
    assert client.post("/api/admin/login", json={"username": "tester", "password": "wrong"}).status_code == 401
    login = client.post("/api/admin/login", json={"username": "tester", "password": "correct horse"})
    assert login.status_code == 200
    assert "httponly" in login.headers["set-cookie"].lower()
    assert client.get("/api/admin/session").json() == {"authenticated": True, "username": "tester"}
    assert client.get("/api/admin/bookings").status_code == 200
    assert client.get("/api/admin/stats").status_code == 200
    assert client.post("/api/admin/logout").status_code == 200
    assert client.get("/api/admin/session").status_code == 401


def test_chat_endpoint_uses_agent_result(client: TestClient, monkeypatch):
    from app.agent import runner

    monkeypatch.setattr(runner, "run_turn", lambda session_id, message: {
        "reply": f"Searching from {message}",
        "awaiting_confirmation": False,
        "receipt_url": None,
        "actions": [{"label": "View booking", "url": "http://localhost:3000/booking/SAF-TEST"}],
        "tool_calls": [{"name": "search_trips"}],
    })
    response = client.post("/api/chat", json={"session_id": "chat-test", "message": "Peshawar"})
    assert response.status_code == 200
    assert response.json()["reply"] == "Searching from Peshawar"
    assert response.json()["actions"] == [{"label": "View booking", "url": "http://localhost:3000/booking/SAF-TEST"}]
    assert "receipt_url" not in response.json()
    assert response.json()["tool_calls"] == [{"name": "search_trips"}]


def test_stripe_webhook_rejects_bad_signature_and_dispatches_valid_event(client: TestClient, monkeypatch):
    import app.api.payments as payment_api

    body = {"id": "evt_test", "type": "checkout.session.completed", "data": {"object": {}}}
    bad = client.post("/api/payments/stripe/webhook", json=body, headers={"Stripe-Signature": "invalid"})
    assert bad.status_code == 400

    monkeypatch.setattr(payment_api.payments, "verify_stripe_signature", lambda raw, signature: signature == "valid")
    monkeypatch.setattr(payment_api.payments, "handle_stripe_webhook", lambda event: {"received": event["id"]})
    good = client.post("/api/payments/stripe/webhook", json=body, headers={"Stripe-Signature": "valid"})
    assert good.status_code == 200
    assert good.json() == {"received": "evt_test"}


def test_internal_email_dispatch_requires_token_and_is_mocked(client: TestClient, monkeypatch):
    import app.api.internal as internal_api

    monkeypatch.setattr(settings, "INTERNAL_API_TOKEN", "scheduler-secret")
    calls = []
    monkeypatch.setattr(internal_api, "dispatch_pending_emails", lambda limit: calls.append(limit) or {"sent": 1})
    assert client.post("/internal/email-outbox/dispatch").status_code == 401
    response = client.post("/internal/email-outbox/dispatch?limit=7", headers={"Authorization": "Bearer scheduler-secret"})
    assert response.status_code == 200
    assert response.json() == {"sent": 1}
    assert calls == [7]


def test_full_booking_flow(client: TestClient):
    tid = client.trip_id  # type: ignore[attr-defined]
    day = (datetime.now(TZ).date() + timedelta(days=1)).isoformat()

    r = client.get("/api/trips", params={"from": "Peshawar", "to": "Islamabad", "date": day})
    assert r.status_code == 200
    assert len(r.json()["trips"]) >= 1

    hold = client.post(
        "/api/bookings/hold",
        json={"trip_id": tid, "seat_numbers": [8, 9], "session_id": "api-test"},
    )
    assert hold.status_code == 200

    conf = client.post(
        "/api/bookings/confirm",
        json={
            "trip_id": tid,
            "seat_numbers": [8, 9],
            "session_id": "api-test",
            "passenger_name": "Test User",
            "passenger_phone": "03001112233",
            "passenger_email": "test@example.com",
        },
    )
    assert conf.status_code == 200
    code = conf.json()["booking_code"]

    got = client.get(f"/api/bookings/{code}")
    assert got.status_code == 200
    assert got.json()["passenger_name"] == "Test User"

    url = conf.json()["receipt_url"]
    filename = url.rsplit("/", 1)[-1]
    from pathlib import Path

    (Path(settings.RECEIPTS_DIR) / filename).unlink()

    pdf = client.get(f"/receipts/{filename}")
    assert pdf.status_code == 200
    assert "pdf" in pdf.headers.get("content-type", "").lower()
    assert pdf.content.startswith(b"%PDF")
    assert pdf.headers["cache-control"] == "private, no-store"
