"""Booking hold / confirm / release endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from app.schemas import ConfirmRequest, HoldRequest, ReleaseRequest
from app.services import booking
from app.services import payments

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


@router.post("/hold")
def hold(body: HoldRequest):
    return booking.hold_seats(body.trip_id, body.seat_numbers, body.session_id)


@router.post("/release")
def release(body: ReleaseRequest):
    return booking.release_seats(body.trip_id, body.seat_numbers, body.session_id)


@router.post("/confirm")
def confirm(body: ConfirmRequest):
    return booking.confirm_booking(
        body.trip_id,
        body.seat_numbers,
        body.session_id,
        body.passenger_name,
        body.passenger_phone,
        body.passenger_email,
    )


@router.post("/{code}/checkout")
def create_checkout(code: str):
    return payments.create_checkout(code)


@router.post("/{code}/demo-payment")
def create_demo_payment(code: str):
    return payments.create_demo_payment(code)


@router.get("/{code}")
def get_booking(code: str):
    return booking.get_booking(code)
