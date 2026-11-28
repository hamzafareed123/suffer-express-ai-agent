"""Transactional outbox and SMTP delivery for booking confirmations."""

from __future__ import annotations

import html
import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.config import settings
from app.db import get_conn
from app.services.catalog import _fmt_local

logger = logging.getLogger(__name__)


def smtp_is_configured() -> bool:
    credentials_ready = (
        not settings.SMTP_AUTH_REQUIRED
        or bool(settings.SMTP_USERNAME and settings.SMTP_PASSWORD)
    )
    return bool(settings.SMTP_HOST and settings.SMTP_FROM_EMAIL and credentials_ready)


def _build_message(row: dict) -> EmailMessage:
    base = settings.FRONTEND_BASE_URL.rstrip("/")
    booking_url = f"{base}/booking/{row['booking_code']}"
    route = f"{row['from_city']} to {row['to_city']}"
    seats = ", ".join(str(seat) for seat in row["seat_numbers"])
    subject = f"Your {settings.COMPANY_NAME} booking {row['booking_code']} is confirmed"
    plain = (
        f"Hello {row['passenger_name']},\n\n"
        f"Your bus booking is confirmed.\n"
        f"Booking reference: {row['booking_code']}\n"
        f"Route: {route}\n"
        f"Departure: {_fmt_local(row['departure_time'])}\n"
        f"Seats: {seats}\n"
        f"Total: PKR {row['total_price_pkr']:,}\n\n"
        f"View your ticket: {booking_url}\n\n"
        f"For help, contact {settings.COMPANY_PHONE} or {settings.COMPANY_EMAIL}.\n"
        f"{settings.COMPANY_NAME}\n"
    )
    safe_name = html.escape(row["passenger_name"])
    safe_route = html.escape(route)
    safe_code = html.escape(row["booking_code"])
    safe_seats = html.escape(seats)
    safe_url = html.escape(booking_url, quote=True)
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    message["To"] = row["recipient"]
    message.set_content(plain)
    message.add_alternative(
        f"""<!doctype html><html><body style="font-family:Arial,sans-serif;color:#12241c">
        <h1 style="color:#0b5d3b">Booking confirmed</h1>
        <p>Hello {safe_name}, your bus seat booking is confirmed.</p>
        <p><strong>Reference:</strong> {safe_code}<br>
        <strong>Route:</strong> {safe_route}<br>
        <strong>Departure:</strong> {_fmt_local(row['departure_time'])}<br>
        <strong>Seats:</strong> {safe_seats}<br>
        <strong>Total:</strong> PKR {row['total_price_pkr']:,}</p>
        <p><a href="{safe_url}" style="background:#0b5d3b;color:white;padding:12px 18px;text-decoration:none;border-radius:6px">View your ticket</a></p>
        <p>For help, contact {html.escape(settings.COMPANY_PHONE)} or {html.escape(settings.COMPANY_EMAIL)}.</p>
        <p>{html.escape(settings.COMPANY_NAME)}</p></body></html>""",
        subtype="html",
    )
    return message


def deliver_booking_confirmation(outbox_id: int) -> str:
    """Deliver one queued confirmation. Failures remain queued for retry."""
    if not smtp_is_configured():
        return "pending_configuration"

    with get_conn() as conn:
        with conn.transaction():
            row = conn.execute(
                """
                SELECT e.id, e.recipient, e.status, e.attempts,
                       b.booking_code, b.passenger_name, b.seat_numbers,
                       b.total_price_pkr, t.departure_time,
                       fc.name AS from_city, tc.name AS to_city
                FROM email_outbox e
                JOIN bookings b ON b.id = e.booking_id
                JOIN trips t ON t.id = b.trip_id
                JOIN routes r ON r.id = t.route_id
                JOIN cities fc ON fc.id = r.from_city_id
                JOIN cities tc ON tc.id = r.to_city_id
                WHERE e.id = %s
                FOR UPDATE OF e
                """,
                (outbox_id,),
            ).fetchone()
            if not row:
                return "not_found"
            if row["status"] == "sent":
                return "sent"

            try:
                message = _build_message(row)
                tls_context = ssl.create_default_context()
                with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
                    smtp.ehlo()
                    if settings.SMTP_USE_STARTTLS:
                        smtp.starttls(context=tls_context)
                        smtp.ehlo()
                    if settings.SMTP_USERNAME:
                        smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                    smtp.send_message(message)
                conn.execute(
                    """
                    UPDATE email_outbox
                    SET status = 'sent', attempts = attempts + 1,
                        sent_at = now(), last_error = NULL
                    WHERE id = %s
                    """,
                    (outbox_id,),
                )
                return "sent"
            except Exception as exc:
                attempts = row["attempts"] + 1
                retry_seconds = min(3600, 30 * (2 ** min(attempts - 1, 7)))
                conn.execute(
                    """
                    UPDATE email_outbox
                    SET attempts = %s,
                        next_attempt_at = now() + (%s * interval '1 second'),
                        last_error = %s
                    WHERE id = %s
                    """,
                    (attempts, retry_seconds, str(exc)[:500], outbox_id),
                )
                logger.warning("Booking confirmation email delivery failed; outbox_id=%s", outbox_id)
                return "pending_retry"


def dispatch_pending_emails(limit: int = 50) -> dict:
    """Attempt due outbox messages; call from a secured scheduler endpoint."""
    with get_conn() as conn:
        ids = conn.execute(
            """
            SELECT id FROM email_outbox
            WHERE status = 'pending' AND next_attempt_at <= now()
            ORDER BY id
            LIMIT %s
            """,
            (limit,),
        ).fetchall()

    outcomes: dict[str, int] = {}
    for row in ids:
        result = deliver_booking_confirmation(row["id"])
        outcomes[result] = outcomes.get(result, 0) + 1
    return {"attempted": len(ids), "outcomes": outcomes}
