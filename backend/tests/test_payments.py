"""Safepay configuration and webhook signature checks."""

import hashlib
import hmac

from fastapi import HTTPException
import pytest

from app.config import settings
from app.services import payments


def test_webhook_signature_uses_raw_sha512_body(monkeypatch):
    secret = "test-webhook-secret"
    body = b'{"token":"evt-1","type":"payment.succeeded"}'
    signature = hmac.new(secret.encode(), body, hashlib.sha512).hexdigest()
    monkeypatch.setattr(settings, "SAFEPAY_WEBHOOK_SECRET", secret)

    assert payments.verify_webhook_signature(body, signature)
    assert not payments.verify_webhook_signature(body + b" ", signature)
    assert not payments.verify_webhook_signature(body, "bad-signature")


def test_checkout_fails_closed_without_all_safepay_credentials(monkeypatch):
    monkeypatch.setattr(settings, "PAYMENT_PROVIDER", "safepay")
    monkeypatch.setattr(settings, "SAFEPAY_ENV", "sandbox")
    monkeypatch.setattr(settings, "SAFEPAY_MERCHANT_API_KEY", "")
    monkeypatch.setattr(settings, "SAFEPAY_SECRET_KEY", "")
    monkeypatch.setattr(settings, "SAFEPAY_WEBHOOK_SECRET", "")

    with pytest.raises(HTTPException) as exc:
        payments.create_checkout("SAF-ABC123")
    assert exc.value.status_code == 503


def test_demo_payments_are_blocked_in_production(monkeypatch):
    monkeypatch.setattr(settings, "DEMO_PAYMENTS_ENABLED", True)
    monkeypatch.setattr(settings, "SAFEPAY_ENV", "production")
    monkeypatch.setattr(settings, "PAYMENT_PROVIDER", "safepay")
    with pytest.raises(HTTPException) as exc:
        payments.create_demo_payment("SAF-ABC123")
    assert exc.value.status_code == 404


def test_stripe_signature_checks_timestamp_and_raw_body(monkeypatch):
    secret = "whsec_test"
    body = b'{"id":"evt_test"}'
    timestamp = 1_800_000_000
    digest = hmac.new(secret.encode(), str(timestamp).encode() + b"." + body, hashlib.sha256).hexdigest()
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", secret)

    assert payments.verify_stripe_signature(body, f"t={timestamp},v1={digest}", now=timestamp)
    assert not payments.verify_stripe_signature(body + b" ", f"t={timestamp},v1={digest}", now=timestamp)
    assert not payments.verify_stripe_signature(body, f"t={timestamp - 400},v1={digest}", now=timestamp)
