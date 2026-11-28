"""Public payment return status and provider webhook endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Header, HTTPException, Request

from app.services import payments

router = APIRouter(prefix="/api/payments", tags=["payments"])


@router.post("/safepay/webhook")
async def safepay_webhook(
    request: Request,
    signature: str | None = Header(default=None, alias="X-SFPY-SIGNATURE"),
):
    raw_body = await request.body()
    if not payments.verify_webhook_signature(raw_body, signature):
        raise HTTPException(status_code=400, detail="Invalid Safepay webhook signature")
    try:
        event = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON webhook body") from None
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid Safepay webhook body")
    return payments.handle_webhook(event)


@router.post("/stripe/webhook")
async def stripe_webhook(
    request: Request,
    signature: str | None = Header(default=None, alias="Stripe-Signature"),
):
    raw_body = await request.body()
    if not payments.verify_stripe_signature(raw_body, signature):
        raise HTTPException(status_code=400, detail="Invalid Stripe webhook signature")
    try:
        event = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="Invalid JSON webhook body") from None
    if not isinstance(event, dict):
        raise HTTPException(status_code=400, detail="Invalid Stripe webhook body")
    return payments.handle_stripe_webhook(event)
