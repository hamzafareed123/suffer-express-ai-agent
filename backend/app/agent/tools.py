"""LangChain tools wrapping the shared service layer."""

from __future__ import annotations

from typing import Optional

from langchain_core.tools import tool

from app.agent.actions import booking_actions, display_payment_status
from app.errors import DomainError
from app.services import booking, catalog, company


def _ok(data):
    return data


def _err(exc: Exception) -> str:
    if isinstance(exc, DomainError):
        return f"ERROR: {exc.message}"
    return f"ERROR: {exc}"


@tool
def search_routes(from_city: str, to_city: str) -> dict | str:
    """Check whether a route exists between two cities and return distance, duration and price range."""
    try:
        return _ok(catalog.search_routes(from_city, to_city))
    except Exception as e:
        return _err(e)


@tool
def list_trips(
    from_city: str,
    to_city: str,
    date: str,
    after_time: str = "",
) -> dict | str:
    """
    List upcoming departures for a route on a given date (YYYY-MM-DD).
    Optional after_time as HH:MM. Returns at most 8 trips.
    """
    try:
        trips = catalog.list_trips(
            from_city,
            to_city,
            date,
            after_time or None,
        )
        return _ok({"trips": trips[:8], "count": len(trips)})
    except Exception as e:
        return _err(e)


@tool
def get_terminal_info(city: str) -> dict | str:
    """Get terminal and pickup point addresses, phones and notes for a city."""
    try:
        return _ok({"terminals": catalog.get_terminals(city)})
    except Exception as e:
        return _err(e)


@tool
def list_destinations(from_city: str) -> dict | str:
    """List cities reachable directly from from_city with duration and starting prices."""
    try:
        return _ok({"destinations": catalog.list_destinations(from_city)})
    except Exception as e:
        return _err(e)


@tool
def get_company_info(topic: str = "") -> dict | str:
    """
    Get company policies and contact.
    Topics: about, luggage, refund, boarding, children, payment, facilities, contact.
    Leave topic empty to list all topics.
    """
    try:
        return _ok(company.get_company_info(topic or None))
    except Exception as e:
        return _err(e)


@tool
def check_seat_availability(trip_id: int) -> dict | str:
    """Return available seat numbers and total available for a trip."""
    try:
        seats = catalog.get_seats(trip_id)
        return _ok(
            {
                "trip_id": trip_id,
                "available_count": seats["available_count"],
                "available_seat_numbers": seats["available_seat_numbers"][:20],
            }
        )
    except Exception as e:
        return _err(e)


@tool
def propose_booking(
    trip_id: int,
    seat_numbers: list[int],
    passenger_name: str,
    passenger_phone: str = "",
) -> str:
    """
    Propose a booking after collecting trip, seats and the passenger name for this booking.
    Ask for a fresh name every booking; reuse a prior passenger name only when asked explicitly.
    Call this tool ALONE (never with other tools). The system holds seats
    and asks the user to confirm. Do not say the booking is confirmed yourself.
    """
    # Body is never executed by ToolNode — intercepted by prepare_booking_node.
    return "Seats will be held and the user will be asked to confirm."


@tool
def get_booking(booking_code: str) -> dict | str:
    """Look up a booking and return its payment status exactly as unpaid, pay at terminal, paid, or failed."""
    try:
        b = booking.get_booking(booking_code)
        return _ok(
            {
                "booking_code": b["booking_code"],
                "status": b["status"],
                "payment_status": display_payment_status(b["payment_status"]),
                "payment_provider": b.get("payment_provider"),
                "from_city": b["from_city"],
                "to_city": b["to_city"],
                "departure_local": b["departure_local"],
                "seat_numbers": b["seat_numbers"],
                "total_price_pkr": b["total_price_pkr"],
                "passenger_name": b["passenger_name"],
                "receipt_url": b.get("receipt_url"),
                "online_payment_available": b.get("online_payment_available", False),
                "actions": booking_actions(b),
            }
        )
    except Exception as e:
        return _err(e)


@tool
def get_booking_status(booking_code: str) -> dict | str:
    """Look up a booking's current booking status, payment status, and departure details."""
    try:
        b = booking.get_booking(booking_code)
        return _ok(
            {
                "booking_code": b["booking_code"],
                "status": b["status"],
                "payment_status": display_payment_status(b["payment_status"]),
                "departure_local": b["departure_local"],
                "from_city": b["from_city"],
                "to_city": b["to_city"],
                "seat_numbers": b["seat_numbers"],
                "receipt_url": b.get("receipt_url"),
                "online_payment_available": b.get("online_payment_available", False),
                "actions": booking_actions(b),
            }
        )
    except Exception as e:
        return _err(e)


@tool
def cancel_booking(booking_code: str, confirmed: bool = False) -> dict | str:
    """Start a booking cancellation. Cancellation requires the user's explicit confirmation."""
    if not confirmed:
        return "ERROR: Cancellation requires explicit user confirmation first."
    try:
        return _ok(booking.cancel_booking(booking_code))
    except Exception as e:
        return _err(e)


INFO_TOOLS = [
    search_routes,
    list_destinations,
    list_trips,
    get_terminal_info,
    get_company_info,
    check_seat_availability,
    get_booking,
    get_booking_status,
]

ALL_TOOLS = INFO_TOOLS + [propose_booking, cancel_booking]
