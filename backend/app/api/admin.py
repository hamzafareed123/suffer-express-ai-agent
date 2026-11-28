"""Authenticated admin endpoints."""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Depends, HTTPException, Response

from app.config import settings
from app.schemas import AdminLoginRequest
from app.security import clear_admin_session, require_admin, set_admin_session, verify_admin_password
from app.services import booking

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/bookings")
def admin_bookings(_admin: str = Depends(require_admin)):
    return {"bookings": booking.list_bookings()}


@router.get("/stats")
def stats(_admin: str = Depends(require_admin)):
    return booking.admin_stats()


@router.post("/login")
def login(body: AdminLoginRequest, response: Response):
    if not settings.ADMIN_PASSWORD_HASH or len(settings.ADMIN_SESSION_SECRET) < 32:
        raise HTTPException(status_code=503, detail="Admin authentication is not configured on the server")
    username_ok = hmac.compare_digest(body.username, settings.ADMIN_USERNAME)
    password_ok = verify_admin_password(body.password, settings.ADMIN_PASSWORD_HASH)
    if not username_ok or not password_ok:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    set_admin_session(response, settings.ADMIN_USERNAME)
    return {"authenticated": True}


@router.get("/session")
def session(admin: str = Depends(require_admin)):
    return {"authenticated": True, "username": admin}


@router.post("/logout")
def logout(response: Response, _admin: str = Depends(require_admin)):
    clear_admin_session(response)
    return {"authenticated": False}
