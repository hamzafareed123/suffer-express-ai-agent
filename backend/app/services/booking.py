"""Booking services: hold, release, confirm, cancel, lookup."""

from __future__ import annotations

import logging
import random
import re
import string
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import settings
from app.db import get_conn
from app.errors import HoldExpiredError, NotFoundError, SeatUnavailableError, ValidationError
from app.services import catalog
from app.services.receipts import generate_receipt_pdf
from app.services.storage import get_storage
from app.services.email import deliver_booking_confirmation, smtp_is_configured

logger = logging.getLogger(__name__)
TZ = ZoneInfo(settings.TIMEZONE)

BOOKING_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _validate_seats(seat_numbers: list[int], total_seats: int) -> list[int]:
    seats = sorted(set(seat_numbers))
    if not (1 <= len(seats) <= settings.MAX_SEATS_PER_BOOKING):
        raise ValidationError(
            f"Select between 1 and {settings.MAX_SEATS_PER_BOOKING} seats"
        )
    if any(n < 1 or n > total_seats for n in seats):
        raise ValidationError(f"Seat numbers must be between 1 and {total_seats}")
    return seats


def normalize_phone(phone: str) -> str:
    """Normalise Pakistani mobile to +92XXXXXXXXXX."""
    raw = re.sub(r"[\s\-]", "", phone.strip())
    if re.fullmatch(r"03\d{9}", raw):
        return "+92" + raw[1:]
    if re.fullmatch(r"\+923\d{9}", raw):
        return raw
    if re.fullmatch(r"923\d{9}", raw):
        return "+" + raw
    raise ValidationError(
        "Phone must be a Pakistani mobile like 03XXXXXXXXX or +923XXXXXXXXX"
    )


def validate_passenger_name(name: str) -> str:
    cleaned = " ".join(name.strip().split())
    if not (2 <= len(cleaned) <= 60):
        raise ValidationError("Passenger name must be 2 to 60 characters")
    return cleaned


def validate_passenger_email(email: str | None) -> str | None:
    if not email:
        return None
    cleaned = email.strip().lower()
    if len(cleaned) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", cleaned):
        raise ValidationError("Enter a valid email address")
    return cleaned


def _make_booking_code() -> str:
    return "SAF-" + "".join(random.choices(BOOKING_CODE_ALPHABET, k=6))


def hold_seats(trip_id: int, seat_numbers: list[int], held_by: str) -> dict:
    """
    Atomically hold seats for held_by.

    Uses a single transaction. If fewer rows update than requested,
    raises SeatUnavailableError so the transaction rolls back (no partial hold).
    """
    if not held_by or not held_by.strip():
        raise ValidationError("held_by (session id) is required")

    with get_conn() as conn:
        trip = conn.execute(
            "SELECT id, price_pkr, total_seats, status FROM trips WHERE id = %s",
            (trip_id,),
        ).fetchone()
        if not trip:
            raise NotFoundError(f"Trip {trip_id} not found")
        if trip["status"] != "scheduled":
            raise ValidationError("This trip is not available for booking")

        seats = _validate_seats(seat_numbers, trip["total_seats"])

        with conn.transaction():
            # 1. Free expired holds on this trip
            conn.execute(
                """
                UPDATE seats
                SET status = 'available', held_by = NULL, held_until = NULL
                WHERE trip_id = %s AND status = 'held' AND held_until < now()
                """,
                (trip_id,),
            )

            # 2. Claim seats that are available, or already held by the same holder
            rows = conn.execute(
                """
                UPDATE seats
                SET status = 'held',
                    held_by = %s,
                    held_until = now() + make_interval(mins => %s)
                WHERE trip_id = %s
                  AND seat_number = ANY(%s)
                  AND (
                    status = 'available'
                    OR (status = 'held' AND held_by = %s)
                  )
                RETURNING seat_number, held_until
                """,
                (
                    held_by,
                    settings.SEAT_HOLD_MINUTES,
                    trip_id,
                    seats,
                    held_by,
                ),
            ).fetchall()

            if len(rows) != len(seats):
                raise SeatUnavailableError(
                    "One or more selected seats are no longer available"
                )

            held_until = rows[0]["held_until"]
            total = trip["price_pkr"] * len(seats)

    return {
        "trip_id": trip_id,
        "seats": seats,
        "held_until": held_until.astimezone(TZ).isoformat(),
        "held_until_local": held_until.astimezone(TZ).strftime("%H:%M"),
        "total_price_pkr": total,
        "price_per_seat_pkr": trip["price_pkr"],
        "hold_minutes": settings.SEAT_HOLD_MINUTES,
    }


def release_seats(trip_id: int, seat_numbers: list[int], held_by: str) -> dict:
    """Free seats currently held by that holder. Idempotent."""
    seats = sorted(set(seat_numbers))
    with get_conn() as conn:
        with conn.transaction():
            rows = conn.execute(
                """
                UPDATE seats
                SET status = 'available', held_by = NULL, held_until = NULL
                WHERE trip_id = %s
                  AND seat_number = ANY(%s)
                  AND status = 'held'
                  AND held_by = %s
                RETURNING seat_number
                """,
                (trip_id, seats, held_by),
            ).fetchall()
    return {
        "trip_id": trip_id,
        "released": [r["seat_number"] for r in rows],
        "requested": seats,
    }


def confirm_booking(
    trip_id: int,
    seat_numbers: list[int],
    held_by: str,
    passenger_name: str,
    passenger_phone: str,
    passenger_email: str | None = None,
) -> dict:
    """
    Confirm an active hold into a permanent booking and generate a receipt PDF.
    """
    name = validate_passenger_name(passenger_name)
    phone = normalize_phone(passenger_phone)
    email = validate_passenger_email(passenger_email)
    seats = sorted(set(seat_numbers))

    with get_conn() as conn:
        trip = conn.execute(
            "SELECT id, price_pkr, total_seats FROM trips WHERE id = %s",
            (trip_id,),
        ).fetchone()
        if not trip:
            raise NotFoundError(f"Trip {trip_id} not found")
        seats = _validate_seats(seats, trip["total_seats"])

        with conn.transaction():
            # Lock requested seat rows
            locked = conn.execute(
                """
                SELECT seat_number, status, held_by, held_until
                FROM seats
                WHERE trip_id = %s AND seat_number = ANY(%s)
                FOR UPDATE
                """,
                (trip_id, seats),
            ).fetchall()

            if len(locked) != len(seats):
                raise SeatUnavailableError("One or more seats do not exist on this trip")

            for row in locked:
                if (
                    row["status"] != "held"
                    or row["held_by"] != held_by
                    or row["held_until"] is None
                    or row["held_until"] < datetime.now(TZ)
                ):
                    raise HoldExpiredError()

            # Insert booking with collision retry on code
            booking_id = None
            booking_code = None
            total = trip["price_pkr"] * len(seats)
            for _ in range(8):
                code = _make_booking_code()
                try:
                    row = conn.execute(
                        """
                        INSERT INTO bookings (
                            booking_code, trip_id, passenger_name, passenger_phone, passenger_email,
                            seat_numbers, total_price_pkr, status
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, 'confirmed')
                        RETURNING id, booking_code, created_at
                        """,
                        (code, trip_id, name, phone, email, seats, total),
                    ).fetchone()
                    booking_id = row["id"]
                    booking_code = row["booking_code"]
                    created_at = row["created_at"]
                    break
                except Exception:
                    continue

            if booking_id is None:
                raise ValidationError("Could not allocate a booking code; please retry")

            email_outbox_id = None
            if email:
                outbox = conn.execute(
                    """
                    INSERT INTO email_outbox (booking_id, recipient)
                    VALUES (%s, %s)
                    RETURNING id
                    """,
                    (booking_id, email),
                ).fetchone()
                email_outbox_id = outbox["id"]

            updated = conn.execute(
                """
                UPDATE seats
                SET status = 'booked',
                    booking_id = %s,
                    held_by = NULL,
                    held_until = NULL
                WHERE trip_id = %s
                  AND seat_number = ANY(%s)
                  AND status = 'held'
                  AND held_by = %s
                RETURNING seat_number
                """,
                (booking_id, trip_id, seats, held_by),
            ).fetchall()

            if len(updated) != len(seats):
                raise SeatUnavailableError("Seats changed during confirmation")

    # Generate receipt after commit
    receipt_url = None
    receipt_path = None
    try:
        booking_dict = get_booking(booking_code)
        pdf_bytes = generate_receipt_pdf(booking_dict)
        storage = get_storage()
        filename = f"{booking_code}.pdf"
        receipt_path = storage.save(filename, pdf_bytes)
        receipt_url = storage.url(filename)
        with get_conn() as conn:
            conn.execute(
                "UPDATE bookings SET receipt_path = %s WHERE booking_code = %s",
                (filename, booking_code),
            )
            conn.commit()
    except Exception:
        logger.exception("Receipt generation failed for %s; booking still valid", booking_code)

    result = get_booking(booking_code)
    result["confirmation_email_status"] = (
        deliver_booking_confirmation(email_outbox_id) if email_outbox_id else "not_provided"
    )
    if receipt_url:
        result["receipt_url"] = receipt_url
    return result


def get_booking(booking_code: str) -> dict:
    code = booking_code.strip().upper()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT b.id, b.booking_code, b.trip_id, b.passenger_name, b.passenger_phone, b.passenger_email,
                   b.seat_numbers, b.total_price_pkr, b.status, b.payment_status, b.paid_at,
                   b.receipt_path, b.created_at,
                   e.status AS email_status,
                   p.provider AS payment_provider,
                   t.departure_time, t.price_pkr, t.bus_type, t.total_seats,
                   r.duration_minutes, r.distance_km,
                   fc.name AS from_city, tc.name AS to_city,
                   ft.name AS from_terminal, ft.address AS from_terminal_address,
                   tt.name AS to_terminal
            FROM bookings b
            JOIN trips t ON t.id = b.trip_id
            JOIN routes r ON r.id = t.route_id
            JOIN cities fc ON fc.id = r.from_city_id
            JOIN cities tc ON tc.id = r.to_city_id
            JOIN terminals ft ON ft.id = t.from_terminal_id
            JOIN terminals tt ON tt.id = t.to_terminal_id
            LEFT JOIN email_outbox e ON e.booking_id = b.id
            LEFT JOIN LATERAL (
                SELECT provider FROM payments WHERE booking_id = b.id ORDER BY created_at DESC LIMIT 1
            ) p ON TRUE
            WHERE b.booking_code = %s
            """,
            (code,),
        ).fetchone()

    if not row:
        raise NotFoundError(f"Booking {code} not found")

    storage = get_storage()
    receipt_url = storage.url(row["receipt_path"]) if row["receipt_path"] else None
    dep = row["departure_time"]
    from app.services.catalog import _fmt_local, _iso

    return {
        "booking_id": row["id"],
        "booking_code": row["booking_code"],
        "trip_id": row["trip_id"],
        "passenger_name": row["passenger_name"],
        "passenger_phone": row["passenger_phone"],
        "passenger_email": row["passenger_email"],
        "seat_numbers": list(row["seat_numbers"]),
        "price_per_seat_pkr": row["price_pkr"],
        "total_price_pkr": row["total_price_pkr"],
        "status": row["status"],
        "payment_status": row["payment_status"],
        "payment_provider": row["payment_provider"],
        "paid_at": row["paid_at"].astimezone(TZ).isoformat() if row["paid_at"] else None,
        "online_payment_available": settings.payment_checkout_provider is not None or settings.demo_payments_available,
        "demo_payment_available": settings.demo_payments_available,
        "payment_checkout_provider": settings.payment_checkout_provider,
        "confirmation_email_status": (
            "pending_configuration"
            if row["email_status"] == "pending" and not smtp_is_configured()
            else row["email_status"] or "not_provided"
        ),
        "receipt_path": row["receipt_path"],
        "receipt_url": receipt_url,
        "created_at": row["created_at"].astimezone(TZ).isoformat(),
        "from_city": row["from_city"],
        "to_city": row["to_city"],
        "bus_type": row["bus_type"],
        "departure_time": _iso(dep),
        "departure_local": _fmt_local(dep),
        "duration_minutes": row["duration_minutes"],
        "distance_km": row["distance_km"],
        "from_terminal": row["from_terminal"],
        "from_terminal_address": row["from_terminal_address"],
        "to_terminal": row["to_terminal"],
        "company_name": settings.COMPANY_NAME,
    }


def cancel_booking(booking_code: str) -> dict:
    """Cancel a booking and free its seats."""
    code = booking_code.strip().upper()
    with get_conn() as conn:
        with conn.transaction():
            row = conn.execute(
                """
                SELECT id, trip_id, seat_numbers, status
                FROM bookings WHERE booking_code = %s
                FOR UPDATE
                """,
                (code,),
            ).fetchone()
            if not row:
                raise NotFoundError(f"Booking {code} not found")
            if row["status"] == "cancelled":
                return get_booking(code)

            conn.execute(
                "UPDATE bookings SET status = 'cancelled' WHERE id = %s",
                (row["id"],),
            )
            conn.execute(
                """
                UPDATE seats
                SET status = 'available', booking_id = NULL, held_by = NULL, held_until = NULL
                WHERE booking_id = %s
                """,
                (row["id"],),
            )
    return get_booking(code)


def release_expired_holds() -> dict:
    """Free all globally expired holds. Useful for Cloud Scheduler in Phase 2."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            UPDATE seats
            SET status = 'available', held_by = NULL, held_until = NULL
            WHERE status = 'held' AND held_until < now()
            RETURNING id
            """
        ).fetchall()
        conn.commit()
    return {"released_count": len(rows)}


def list_bookings(limit: int = 50) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT b.booking_code, b.passenger_name, b.passenger_phone,
                   b.seat_numbers, b.total_price_pkr, b.status, b.payment_status, b.created_at,
                   p.provider AS payment_provider,
                   b.passenger_email,
                   fc.name AS from_city, tc.name AS to_city, t.bus_type,
                   t.departure_time
            FROM bookings b
            JOIN trips t ON t.id = b.trip_id
            JOIN routes r ON r.id = t.route_id
            JOIN cities fc ON fc.id = r.from_city_id
            JOIN cities tc ON tc.id = r.to_city_id
            LEFT JOIN LATERAL (
                SELECT provider FROM payments WHERE booking_id = b.id ORDER BY created_at DESC LIMIT 1
            ) p ON TRUE
            ORDER BY b.created_at DESC
            LIMIT %s
            """,
            (limit,),
        ).fetchall()

    from app.services.catalog import _fmt_local, _iso

    return [
        {
            "booking_code": r["booking_code"],
            "passenger_name": r["passenger_name"],
            "passenger_phone": r["passenger_phone"],
            "seat_numbers": list(r["seat_numbers"]),
            "total_price_pkr": r["total_price_pkr"],
            "status": r["status"],
            "payment_status": r["payment_status"],
            "payment_provider": r["payment_provider"],
            "from_city": r["from_city"],
            "to_city": r["to_city"],
            "bus_type": r["bus_type"],
            "departure_time": _iso(r["departure_time"]),
            "departure_local": _fmt_local(r["departure_time"]),
            "created_at": r["created_at"].astimezone(TZ).isoformat(),
        }
        for r in rows
    ]


def admin_stats() -> dict:
    with get_conn() as conn:
        totals = conn.execute(
            """
            SELECT
              COUNT(*) FILTER (WHERE status = 'confirmed') AS total_bookings,
              COALESCE(SUM(b.total_price_pkr) FILTER (WHERE b.payment_status = 'paid' AND EXISTS (
                   SELECT 1 FROM payments p WHERE p.booking_id = b.id AND p.provider = 'safepay' AND p.status = 'paid'
              )), 0) AS revenue_pkr
            FROM bookings b
            """
        ).fetchone()

        occ = conn.execute(
            """
            SELECT fc.name AS from_city, tc.name AS to_city,
                   COUNT(*) AS seat_count,
                   COUNT(*) FILTER (WHERE s.status = 'booked') AS booked_count
            FROM seats s
            JOIN trips t ON t.id = s.trip_id
            JOIN routes r ON r.id = t.route_id
            JOIN cities fc ON fc.id = r.from_city_id
            JOIN cities tc ON tc.id = r.to_city_id
            WHERE t.status = 'scheduled' AND t.departure_time > now()
            GROUP BY fc.name, tc.name
            ORDER BY fc.name, tc.name
            """
        ).fetchall()

    route_occupancy = []
    occ_values = []
    for r in occ:
        pct = round(100.0 * r["booked_count"] / r["seat_count"], 1) if r["seat_count"] else 0.0
        occ_values.append(pct)
        route_occupancy.append(
            {
                "from_city": r["from_city"],
                "to_city": r["to_city"],
                "occupancy_percent": pct,
            }
        )

    avg_occ = round(sum(occ_values) / len(occ_values), 1) if occ_values else 0.0
    return {
        "total_bookings": int(totals["total_bookings"]),
        "revenue_pkr": int(totals["revenue_pkr"]),
        "average_occupancy_percent": avg_occ,
        "route_occupancy": route_occupancy,
    }
