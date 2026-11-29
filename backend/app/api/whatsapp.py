"""FastAPI router for WhatsApp Cloud API webhook.

Endpoints
---------
GET  /api/whatsapp/webhook   – Meta verification challenge
POST /api/whatsapp/webhook   – Incoming messages & status updates
GET  /api/whatsapp/status    – Health-check; indicates whether Cloud API creds are set
"""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from app.agent.runner import run_turn
from app.config import settings
from app.services import whatsapp as whatsapp_service

logger = logging.getLogger("safar_express.whatsapp")

router = APIRouter(prefix="/api/whatsapp", tags=["whatsapp"])


# ---------------------------------------------------------------------------
# Webhook verification (Meta sends a GET to confirm the endpoint)
# ---------------------------------------------------------------------------


@router.get("/webhook")
def verify_webhook(
    hub_mode: str = Query(default="", alias="hub.mode"),
    hub_challenge: str = Query(default="", alias="hub.challenge"),
    hub_verify_token: str = Query(default="", alias="hub.verify_token"),
) -> PlainTextResponse:
    """Respond to Meta's webhook subscription confirmation challenge.

    Meta sends ``hub.verify_token`` which must match our configured secret.
    On success we echo ``hub.challenge`` back as plain text.
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        logger.info("WhatsApp webhook verified successfully")
        return PlainTextResponse(hub_challenge)

    logger.warning(
        "WhatsApp webhook verification failed — mode=%s token_match=%s",
        hub_mode,
        hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN,
    )
    raise HTTPException(status_code=403, detail="Webhook verification failed")


# ---------------------------------------------------------------------------
# Incoming messages (Meta POSTs here for every new message / status update)
# ---------------------------------------------------------------------------


@router.post("/webhook")
async def receive_webhook(
    request: Request,
    x_hub_signature_256: str | None = Header(default=None),
) -> dict:
    """Process an inbound WhatsApp message and reply via the AI agent.

    Flow:
    1. Verify HMAC-SHA256 signature (skipped if ``WHATSAPP_APP_SECRET`` not set).
    2. Parse payload → extract sender phone + message text.
    3. Route through the LangGraph booking agent using ``run_turn()``.
    4. Append plain-text action URLs (booking, payment, receipt) to the reply.
    5. Send reply back via Meta Cloud API (skipped if credentials absent).
    6. Always return ``{"received": True}`` so Meta does not retry.
    """
    raw_body = await request.body()

    # --- Signature check ---
    if not whatsapp_service.verify_meta_signature(raw_body, x_hub_signature_256):
        logger.warning("WhatsApp webhook rejected — bad HMAC signature")
        raise HTTPException(status_code=400, detail="Invalid signature")

    # --- Parse payload ---
    try:
        payload = json.loads(raw_body)
    except json.JSONDecodeError:
        logger.error("WhatsApp webhook: non-JSON body received")
        raise HTTPException(status_code=400, detail="Invalid JSON")

    parsed = whatsapp_service.extract_incoming_message(payload)
    if parsed is None:
        # Status updates, read receipts, non-text — acknowledge silently
        return {"received": True}

    from_phone, user_text = parsed
    session_id = f"wa:{from_phone}"

    logger.info("WhatsApp message from %s: %.80s…", from_phone, user_text)

    # --- Run agent ---
    try:
        result = run_turn(session_id, user_text)
    except Exception:
        logger.exception("Agent error for WhatsApp session %s", session_id)
        # Send a graceful fallback message so the user is not left hanging
        fallback = (
            "Sorry, I ran into a temporary issue. Please try again in a moment, "
            "or contact us directly for assistance."
        )
        if settings.whatsapp_cloud_configured:
            whatsapp_service.send_whatsapp_message(from_phone, fallback)
        return {"received": True}

    # --- Build reply text ---
    reply: str = result.get("reply") or ""

    # Append action links as plain text (WhatsApp doesn't support buttons in free tier)
    for action in result.get("actions") or []:
        label = action.get("label", "Link")
        url = action.get("url", "")
        if url:
            reply += f"\n\n{label}:\n{url}"

    # --- Send reply ---
    if settings.whatsapp_cloud_configured and reply:
        try:
            whatsapp_service.send_whatsapp_message(from_phone, reply)
        except Exception:
            logger.exception("Failed to send WhatsApp reply to %s", from_phone)

    return {"received": True}


# ---------------------------------------------------------------------------
# Status endpoint (useful for health dashboards / admin)
# ---------------------------------------------------------------------------


@router.get("/status")
def whatsapp_status() -> dict:
    """Return whether WhatsApp Cloud API credentials are configured."""
    return {
        "configured": settings.whatsapp_cloud_configured,
        "phone_number_id_set": bool(settings.WHATSAPP_PHONE_NUMBER_ID),
        "access_token_set": bool(settings.WHATSAPP_ACCESS_TOKEN),
        "verify_token_set": bool(settings.WHATSAPP_VERIFY_TOKEN),
        "app_secret_set": bool(settings.WHATSAPP_APP_SECRET),
    }
