"""Build chat action buttons from authoritative booking data."""

from __future__ import annotations

from app.config import settings


def display_payment_status(status: str) -> str:
    """Return the concise payment state the agent should report verbatim."""
    return {
        "pay_at_terminal": "pay at terminal",
        "pending": "unpaid",
        "refund_pending": "refund pending",
        "refunded": "refunded",
    }.get(status, status)


def booking_actions(booking: dict) -> list[dict[str, str]]:
    code = booking["booking_code"]
    booking_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/booking/{code}"
    actions: list[dict[str, str]] = []
    if booking.get("receipt_url"):
        actions.append({"label": "Download receipt", "url": booking["receipt_url"]})
    actions.append({"label": "View booking", "url": booking_url})

    status = display_payment_status(str(booking.get("payment_status", "")))
    if booking.get("online_payment_available") and status in {"unpaid", "pay at terminal", "failed"}:
        actions.append({"label": "Pay online", "url": booking_url})
    return actions
