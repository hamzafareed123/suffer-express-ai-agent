"""Public catalog endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.services import catalog, company

router = APIRouter(prefix="/api", tags=["public"])


@router.get("/cities")
def cities():
    return {"cities": catalog.list_cities()}


@router.get("/routes")
def routes():
    return {"routes": catalog.list_all_routes()}


@router.get("/trips")
def trips(
    from_: str = Query(..., alias="from"),
    to: str = Query(...),
    date: str = Query(..., description="YYYY-MM-DD"),
    after_time: str | None = Query(None, description="HH:MM"),
):
    return {"trips": catalog.list_trips(from_, to, date, after_time)}


@router.get("/trips/{trip_id}")
def trip_detail(trip_id: int):
    return catalog.get_trip(trip_id)


@router.get("/trips/{trip_id}/seats")
def trip_seats(trip_id: int):
    return catalog.get_seats(trip_id)


@router.get("/terminals")
def terminals(city: str = Query(...)):
    return {"terminals": catalog.get_terminals(city)}


@router.get("/destinations")
def destinations(from_: str = Query(..., alias="from")):
    return {"from_city": from_, "destinations": catalog.list_destinations(from_)}


@router.get("/company")
def company_info(topic: str | None = None):
    return company.get_company_info(topic)
