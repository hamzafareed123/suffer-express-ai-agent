"""Safepay hosted checkout, payment state, and signed webhook processing."""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import time
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException

from app.config import settings
from app.db import get_conn
from app.errors import NotFoundError, ValidationError

logger = logging.getLogger(__name__)
CHECKOUT_TTL = timedelta(minutes=55)
STRIPE_SIGNATURE_TOLERANCE_SECONDS = 300


def verify_webhook_signature(raw_body: bytes, signature: str | None) -> bool:
    if not settings.SAFEPAY_WEBHOOK_SECRET or not signature:
        return False
    expected = hmac.new(
        settings.SAFEPAY_WEBHOOK_SECRET.encode("utf-8"), raw_body, hashlib.sha512
    ).hexdigest()
    return hmac.compare_digest(expected, signature.strip().lower())


def verify_stripe_signature(raw_body: bytes, signature: str | None, *, now: int | None = None) -> bool:
    """Verify Stripe's timestamped HMAC-SHA256 signature on the raw body."""
    if not settings.STRIPE_WEBHOOK_SECRET or not signature:
        return False
    fields: dict[str, list[str]] = {}
    for part in signature.split(","):
        key, separator, value = part.strip().partition("=")
        if separator:
            fields.setdefault(key, []).append(value)
    timestamps = fields.get("t", [])
    try:
        timestamp = int(timestamps[0])
    except (IndexError, ValueError):
        return False
    current = int(time.time()) if now is None else now
    if abs(current - timestamp) > STRIPE_SIGNATURE_TOLERANCE_SECONDS:
        return False
    signed_payload = str(timestamp).encode("ascii") + b"." + raw_body
    expected = hmac.new(
        settings.STRIPE_WEBHOOK_SECRET.encode("utf-8"), signed_payload, hashlib.sha256
    ).hexdigest()
    return any(hmac.compare_digest(expected, candidate) for candidate in fields.get("v1", []))


def _safepay_request(path: str, *, payload: dict | None = None) -> dict:
    url = f"{settings.safepay_api_base}{path}"
    headers = {
        "X-SFPY-MERCHANT-SECRET": settings.SAFEPAY_SECRET_KEY,
        "Accept": "application/json",
    }
    try:
        with httpx.Client(timeout=20) as client:
            response = client.post(url, headers=headers, json=payload) if payload is not None else client.post(url, headers=headers)
            response.raise_for_status()
            result = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Safepay request failed for %s (%s)", path, type(exc).__name__)
        raise HTTPException(status_code=502, detail="Could not create a Safepay checkout session") from None
    status = result.get("status") if isinstance(result, dict) else None
    errors = status.get("errors") if isinstance(status, dict) else None
    if not isinstance(result, dict) or errors:
        raise HTTPException(status_code=502, detail="Safepay could not create a checkout session")
    return result


def _checkout_url(tracker: str, auth_token: str, order_id: str, *, redirect: str, cancel: str) -> str:
    query = urlencode(
        {
            "tbt": auth_token,
            "tracker": tracker,
            "order_id": order_id,
            "environment": settings.safepay_checkout_environment,
            "source": "hosted",
            "redirect_url": redirect,
            "cancel_url": cancel,
        }
    )
    return f"{settings.safepay_api_base}/embedded/?{query}"


def create_checkout(booking_code: str) -> dict:
    if settings.PAYMENT_PROVIDER == "stripe":
        return create_stripe_checkout(booking_code)
    if settings.PAYMENT_PROVIDER != "safepay":
        raise HTTPException(status_code=503, detail="No online payment provider is selected")
    return create_safepay_checkout(booking_code)


def create_safepay_checkout(booking_code: str) -> dict:
    """Create or return the live hosted checkout URL for a booking."""
    if not settings.safepay_is_configured:
        raise HTTPException(status_code=503, detail="Safepay credentials and webhook secret are not configured")

    code = booking_code.strip().upper()
    with get_conn() as conn:
        with conn.transaction():
            booking = conn.execute(
                """
                SELECT id, booking_code, total_price_pkr, status, payment_status
                FROM bookings WHERE booking_code = %s FOR UPDATE
                """,
                (code,),
            ).fetchone()
            if not booking:
                raise NotFoundError(f"Booking {code} not found")
            if booking["status"] != "confirmed":
                raise ValidationError("Only confirmed bookings can be paid")
            if booking["payment_status"] == "paid":
                raise ValidationError("This booking has already been paid")

            active = conn.execute(
                """
                SELECT tracker_token, checkout_url, expires_at
                FROM payments
                WHERE booking_id = %s AND provider = %s AND status = 'pending' AND expires_at > now()
                ORDER BY created_at DESC LIMIT 1
                """,
                (booking["id"], "safepay" if settings.SAFEPAY_ENV == "production" else "safepay_sandbox"),
            ).fetchone()
            if active:
                return {
                    "booking_code": code,
                    "checkout_url": active["checkout_url"],
                    "payment_status": "pending",
                    "expires_at": active["expires_at"].isoformat(),
                }

            amount_minor = int(booking["total_price_pkr"]) * 100
            setup = _safepay_request(
                "/order/payments/v3/",
                payload={
                    "merchant_api_key": settings.SAFEPAY_MERCHANT_API_KEY,
                    "intent": "CYBERSOURCE",
                    "mode": "payment",
                    "entry_mode": "raw",
                    "currency": "PKR",
                    "amount": amount_minor,
                    "order_id": code,
                    "metadata": {"order_id": code},
                    "include_fees": False,
                },
            )
            tracker = (setup.get("data") or {}).get("tracker") or {}
            tracker_token = tracker.get("token")
            if not tracker_token:
                raise HTTPException(status_code=502, detail="Safepay returned no payment tracker")

            passport = _safepay_request("/client/passport/v1/token")
            auth_token = passport.get("data")
            if not isinstance(auth_token, str) or not auth_token:
                raise HTTPException(status_code=502, detail="Safepay returned no checkout authentication token")

            base = settings.FRONTEND_BASE_URL.rstrip("/")
            page = f"{base}/booking/{code}"
            checkout_url = _checkout_url(
                tracker_token,
                auth_token,
                code,
                redirect=f"{page}?payment=return",
                cancel=f"{page}?payment=cancelled",
            )
            expires_at = datetime.now(timezone.utc) + CHECKOUT_TTL
            conn.execute(
                """
                INSERT INTO payments (booking_id, provider, tracker_token, amount_minor, currency, status, checkout_url, expires_at)
                VALUES (%s, %s, %s, %s, 'PKR', 'pending', %s, %s)
                """,
                (booking["id"], "safepay" if settings.SAFEPAY_ENV == "production" else "safepay_sandbox", tracker_token, amount_minor, checkout_url, expires_at),
            )
            conn.execute(
                "UPDATE bookings SET payment_status = 'pending' WHERE id = %s",
                (booking["id"],),
            )

    return {
        "booking_code": code,
        "checkout_url": checkout_url,
        "payment_status": "pending",
        "expires_at": expires_at.isoformat(),
    }


def create_stripe_checkout(booking_code: str) -> dict:
    """Create a Stripe test-mode Checkout Session for a confirmed booking."""
    if not settings.stripe_is_configured:
        raise HTTPException(status_code=503, detail="Stripe test keys and webhook secret are not configured")

    code = booking_code.strip().upper()
    with get_conn() as conn:
        with conn.transaction():
            booking = conn.execute(
                """
                SELECT id, booking_code, total_price_pkr, status, payment_status, passenger_email
                FROM bookings WHERE booking_code = %s FOR UPDATE
                """,
                (code,),
            ).fetchone()
            if not booking:
                raise NotFoundError(f"Booking {code} not found")
            if booking["status"] != "confirmed":
                raise ValidationError("Only confirmed bookings can be paid")
            if booking["payment_status"] == "paid":
                raise ValidationError("This booking has already been paid")

            active = conn.execute(
                """
                SELECT tracker_token, checkout_url, expires_at
                FROM payments WHERE booking_id = %s AND provider = 'stripe_test'
                  AND status = 'pending' AND expires_at > now()
                ORDER BY created_at DESC LIMIT 1
                """,
                (booking["id"],),
            ).fetchone()
            if active:
                return {
                    "booking_code": code,
                    "checkout_url": active["checkout_url"],
                    "payment_status": "pending",
                    "payment_provider": "stripe",
                    "expires_at": active["expires_at"].isoformat(),
                }

            base = settings.FRONTEND_BASE_URL.rstrip("/")
            page = f"{base}/booking/{code}"
            form = {
                "mode": "payment",
                "success_url": f"{page}?payment=return&session_id={{CHECKOUT_SESSION_ID}}",
                "cancel_url": f"{page}?payment=cancelled",
                "client_reference_id": code,
                "customer_email": booking["passenger_email"] or "",
                "line_items[0][price_data][currency]": "pkr",
                "line_items[0][price_data][product_data][name]": f"Safar Express bus booking {code}",
                "line_items[0][price_data][unit_amount]": str(int(booking["total_price_pkr"]) * 100),
                "line_items[0][quantity]": "1",
                "metadata[booking_code]": code,
                "payment_intent_data[metadata][booking_code]": code,
            }
            form = {key: value for key, value in form.items() if value != ""}
            try:
                response = httpx.post(
                    "https://api.stripe.com/v1/checkout/sessions",
                    data=form,
                    auth=(settings.STRIPE_SECRET_KEY, ""),
                    timeout=20,
                )
                response.raise_for_status()
                session = response.json()
            except httpx.HTTPStatusError as exc:
                try:
                    stripe_error = exc.response.json().get("error", {})
                except (ValueError, AttributeError):
                    stripe_error = {}
                error_code = stripe_error.get("code") if isinstance(stripe_error, dict) else None
                error_param = stripe_error.get("param") if isinstance(stripe_error, dict) else None
                error_type = stripe_error.get("type") if isinstance(stripe_error, dict) else None
                error_message = stripe_error.get("message") if isinstance(stripe_error, dict) else None
                if isinstance(error_message, str):
                    error_message = re.sub(r"\b(?:sk|rk)_(?:test|live)_[A-Za-z0-9]+\b", "[redacted key]", error_message)
                    error_message = re.sub(r"\bwhsec_[A-Za-z0-9]+\b", "[redacted secret]", error_message)
                    error_message = error_message[:400]
                logger.warning(
                    "Stripe rejected test checkout status=%s type=%s code=%s param=%s message=%s",
                    exc.response.status_code,
                    error_type,
                    error_code,
                    error_param,
                    error_message,
                )
                if error_code == "invalid_api_key":
                    detail = "Stripe rejected the test key. Check STRIPE_SECRET_KEY and restart the backend."
                elif isinstance(error_message, str) and error_message:
                    detail = f"Stripe error ({error_code or error_type or exc.response.status_code}): {error_message}"
                elif isinstance(error_code, str):
                    param_hint = f", field {error_param}" if isinstance(error_param, str) else ""
                    detail = f"Stripe rejected checkout ({error_code}{param_hint})."
                else:
                    detail = "Stripe rejected checkout. Check the backend log for the HTTP status."
                raise HTTPException(status_code=502, detail=detail) from None
            except (httpx.HTTPError, ValueError) as exc:
                logger.warning("Stripe test checkout failed (%s)", type(exc).__name__)
                raise HTTPException(status_code=502, detail="Could not create a Stripe test checkout") from None

            session_id = session.get("id") if isinstance(session, dict) else None
            checkout_url = session.get("url") if isinstance(session, dict) else None
            if not isinstance(session_id, str) or not isinstance(checkout_url, str):
                raise HTTPException(status_code=502, detail="Stripe returned an invalid checkout session")
            expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
            conn.execute(
                """
                INSERT INTO payments (booking_id, provider, tracker_token, amount_minor, currency,
                    status, checkout_url, expires_at)
                VALUES (%s, 'stripe_test', %s, %s, 'PKR', 'pending', %s, %s)
                """,
                (booking["id"], session_id, int(booking["total_price_pkr"]) * 100, checkout_url, expires_at),
            )
            conn.execute("UPDATE bookings SET payment_status = 'pending' WHERE id = %s", (booking["id"],))

    return {
        "booking_code": code,
        "checkout_url": checkout_url,
        "payment_status": "pending",
        "payment_provider": "stripe",
        "expires_at": expires_at.isoformat(),
    }


def create_demo_payment(booking_code: str) -> dict:
    """Record an explicitly simulated payment for local demos only."""
    if not settings.demo_payments_available:
        raise HTTPException(status_code=404, detail="Demo payments are not enabled")

    code = booking_code.strip().upper()
    with get_conn() as conn:
        with conn.transaction():
            booking = conn.execute(
                """
                SELECT id, booking_code, total_price_pkr, status, payment_status
                FROM bookings WHERE booking_code = %s FOR UPDATE
                """,
                (code,),
            ).fetchone()
            if not booking:
                raise NotFoundError(f"Booking {code} not found")
            if booking["status"] != "confirmed":
                raise ValidationError("Only confirmed bookings can be paid")
            if booking["payment_status"] == "paid":
                raise ValidationError("This booking has already been paid")

            conn.execute(
                """
                INSERT INTO payments (
                    booking_id, provider, tracker_token, amount_minor, currency,
                    status, checkout_url, expires_at
                ) VALUES (%s, 'demo', %s, %s, 'PKR', 'paid', %s, now())
                """,
                (
                    booking["id"],
                    f"demo_{uuid.uuid4().hex}",
                    int(booking["total_price_pkr"]) * 100,
                    f"demo://safarai/{code}",
                ),
            )
            conn.execute(
                """
                UPDATE bookings
                SET payment_status = 'paid', paid_at = COALESCE(paid_at, now())
                WHERE id = %s
                """,
                (booking["id"],),
            )

    return {
        "booking_code": code,
        "payment_status": "paid",
        "payment_provider": "demo",
        "simulated": True,
        "message": "Demo payment recorded. No money was charged.",
    }


def handle_webhook(event: dict) -> dict:
    """Persist a Safepay event idempotently and reconcile only known trackers."""
    event_token = event.get("token")
    event_type = event.get("type")
    data = event.get("data")
    if not isinstance(event_token, str) or not isinstance(event_type, str) or not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Invalid Safepay webhook body")
    if event_type not in {"payment.succeeded", "payment.failed"}:
        return {"received": True, "processed": False}

    tracker_token = data.get("tracker")
    if not isinstance(tracker_token, str):
        raise HTTPException(status_code=400, detail="Safepay webhook has no tracker")

    with get_conn() as conn:
        with conn.transaction():
            inserted = conn.execute(
                """
                INSERT INTO payment_webhook_events (event_token, event_type)
                VALUES (%s, %s) ON CONFLICT DO NOTHING RETURNING event_token
                """,
                (event_token, event_type),
            ).fetchone()
            if not inserted:
                return {"received": True, "duplicate": True}

            payment = conn.execute(
                """
                SELECT p.id, p.booking_id, p.amount_minor, p.currency, p.status
                FROM payments p WHERE p.tracker_token = %s FOR UPDATE
                """,
                (tracker_token,),
            ).fetchone()
            if not payment:
                raise HTTPException(status_code=404, detail="Payment tracker not found")

            if event_type == "payment.succeeded":
                if data.get("state") != "TRACKER_ENDED":
                    raise HTTPException(status_code=400, detail="Safepay payment is not complete")
                try:
                    event_amount = int(data.get("amount"))
                except (TypeError, ValueError):
                    raise HTTPException(status_code=400, detail="Webhook amount is invalid") from None
                if event_amount != payment["amount_minor"] or data.get("currency") != payment["currency"]:
                    raise HTTPException(status_code=400, detail="Webhook amount does not match the booking")

            if event_type == "payment.succeeded" and payment["status"] != "refunded":
                conn.execute(
                    "UPDATE payments SET status = 'paid', updated_at = now() WHERE id = %s AND status <> 'refunded'",
                    (payment["id"],),
                )
                conn.execute(
                    "UPDATE bookings SET payment_status = 'paid', paid_at = COALESCE(paid_at, now()) WHERE id = %s",
                    (payment["booking_id"],),
                )
            elif event_type == "payment.failed" and payment["status"] not in {"paid", "refunded"}:
                conn.execute(
                    "UPDATE payments SET status = 'failed', updated_at = now() WHERE id = %s",
                    (payment["id"],),
                )
                conn.execute(
                    "UPDATE bookings SET payment_status = 'failed' WHERE id = %s AND payment_status <> 'paid'",
                    (payment["booking_id"],),
                )
    return {"received": True, "processed": True}


def handle_stripe_webhook(event: dict) -> dict:
    """Mark a Stripe test booking paid only from a matching completed Session."""
    event_id = event.get("id")
    event_type = event.get("type")
    if not isinstance(event_id, str) or not isinstance(event_type, str):
        raise HTTPException(status_code=400, detail="Invalid Stripe webhook body")
    if event.get("livemode") is not False:
        raise HTTPException(status_code=400, detail="Live Stripe events are disabled")
    if event_type != "checkout.session.completed":
        return {"received": True, "processed": False}
    data = event.get("data")
    session = data.get("object") if isinstance(data, dict) else None
    if not isinstance(session, dict) or session.get("payment_status") != "paid":
        return {"received": True, "processed": False}
    session_id = session.get("id")
    if not isinstance(session_id, str):
        raise HTTPException(status_code=400, detail="Stripe session has no ID")

    with get_conn() as conn:
        with conn.transaction():
            inserted = conn.execute(
                """INSERT INTO payment_webhook_events (event_token, event_type)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING RETURNING event_token""",
                (event_id, event_type),
            ).fetchone()
            if not inserted:
                return {"received": True, "duplicate": True}
            payment = conn.execute(
                """SELECT p.id, p.booking_id, p.amount_minor, p.currency, p.status, b.booking_code
                   FROM payments p JOIN bookings b ON b.id = p.booking_id
                   WHERE p.provider = 'stripe_test' AND p.tracker_token = %s FOR UPDATE OF p""",
                (session_id,),
            ).fetchone()
            if not payment:
                raise HTTPException(status_code=404, detail="Stripe checkout session not found")
            try:
                amount = int(session.get("amount_total"))
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="Stripe session amount is invalid") from None
            currency = session.get("currency")
            if amount != payment["amount_minor"] or not isinstance(currency, str) or currency.upper() != payment["currency"]:
                raise HTTPException(status_code=400, detail="Stripe session amount does not match the booking")
            metadata = session.get("metadata") if isinstance(session.get("metadata"), dict) else {}
            if session.get("client_reference_id") != payment["booking_code"] or metadata.get("booking_code") != payment["booking_code"]:
                raise HTTPException(status_code=400, detail="Stripe session does not match the booking")
            conn.execute(
                "UPDATE payments SET status = 'paid', updated_at = now() WHERE id = %s AND status <> 'refunded'",
                (payment["id"],),
            )
            conn.execute(
                """UPDATE bookings SET payment_status = 'paid', paid_at = COALESCE(paid_at, now())
                   WHERE id = %s""",
                (payment["booking_id"],),
            )
    return {"received": True, "processed": True}
