"""Internal endpoints for Phase 2 schedulers."""

from __future__ import annotations

import hmac

from fastapi import APIRouter, Header, HTTPException, Query

from app.config import settings
from app.services import booking
from app.services.email import dispatch_pending_emails

router = APIRouter(prefix="/internal", tags=["internal"])


@router.post("/release-expired")
def release_expired(authorization: str | None = Header(default=None)):
    """Free expired seat holds. Cloud Scheduler will call this in Phase 2."""
    _require_internal_token(authorization)
    return booking.release_expired_holds()


@router.post("/email-outbox/dispatch")
def dispatch_emails(
    limit: int = Query(default=50, ge=1, le=200),
    authorization: str | None = Header(default=None),
):
    """Retry due confirmation messages from a trusted scheduled worker."""
    _require_internal_token(authorization)
    return dispatch_pending_emails(limit)


def _require_internal_token(authorization: str | None) -> None:
    if not settings.INTERNAL_API_TOKEN:
        raise HTTPException(status_code=503, detail="Internal API authentication is not configured")
    expected = f"Bearer {settings.INTERNAL_API_TOKEN}"
    if not authorization or not hmac.compare_digest(authorization, expected):
        raise HTTPException(status_code=401, detail="Internal API token required")
