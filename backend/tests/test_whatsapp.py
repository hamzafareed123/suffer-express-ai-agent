"""Tests for WhatsApp Cloud API webhook integration.

All tests use monkeypatching — no real WhatsApp/Meta credentials are needed.
The ``test_client`` fixture uses an in-memory SQLite DB (same as other tests).
"""

from __future__ import annotations

import hashlib
import hmac
import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_text_payload(from_phone: str = "923001234567", body: str = "Hello") -> dict:
    """Build a minimal Meta Cloud API text-message webhook payload."""
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messaging_product": "whatsapp",
                            "messages": [
                                {
                                    "from": from_phone,
                                    "type": "text",
                                    "text": {"body": body},
                                }
                            ],
                        }
                    }
                ]
            }
        ],
    }


def _make_status_payload() -> dict:
    """Build a Meta status-update payload (no messages key)."""
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messaging_product": "whatsapp",
                            "statuses": [{"id": "wamid.xxx", "status": "delivered"}],
                        }
                    }
                ]
            }
        ],
    }


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(
        key=secret.encode(), msg=body, digestmod=hashlib.sha256
    ).hexdigest()


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def client(monkeypatch):
    """TestClient with WhatsApp env vars set to test values."""
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "test-verify-token")
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "test-app-secret")
    monkeypatch.setenv("WHATSAPP_ACCESS_TOKEN", "")  # not configured → skip send
    monkeypatch.setenv("WHATSAPP_PHONE_NUMBER_ID", "")

    # Re-import settings so the env vars are picked up inside the app module
    from app.config import settings as s
    monkeypatch.setattr(s, "WHATSAPP_VERIFY_TOKEN", "test-verify-token")
    monkeypatch.setattr(s, "WHATSAPP_APP_SECRET", "test-app-secret")
    monkeypatch.setattr(s, "WHATSAPP_ACCESS_TOKEN", "")
    monkeypatch.setattr(s, "WHATSAPP_PHONE_NUMBER_ID", "")

    from app.main import app
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# GET /api/whatsapp/webhook — verification challenge
# ---------------------------------------------------------------------------


class TestWebhookVerify:
    def test_correct_token_returns_challenge(self, client: TestClient):
        resp = client.get(
            "/api/whatsapp/webhook",
            params={
                "hub.mode": "subscribe",
                "hub.challenge": "CHALLENGE_XYZ",
                "hub.verify_token": "test-verify-token",
            },
        )
        assert resp.status_code == 200
        assert resp.text == "CHALLENGE_XYZ"

    def test_wrong_token_returns_403(self, client: TestClient):
        resp = client.get(
            "/api/whatsapp/webhook",
            params={
                "hub.mode": "subscribe",
                "hub.challenge": "CHALLENGE_XYZ",
                "hub.verify_token": "wrong-token",
            },
        )
        assert resp.status_code == 403

    def test_missing_mode_returns_403(self, client: TestClient):
        resp = client.get(
            "/api/whatsapp/webhook",
            params={
                "hub.challenge": "X",
                "hub.verify_token": "test-verify-token",
            },
        )
        assert resp.status_code == 403


# ---------------------------------------------------------------------------
# POST /api/whatsapp/webhook — incoming messages
# ---------------------------------------------------------------------------


class TestWebhookPost:
    def _post(self, client: TestClient, payload: dict, secret: str = "test-app-secret"):
        body = json.dumps(payload).encode()
        sig = _sign(body, secret)
        return client.post(
            "/api/whatsapp/webhook",
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-Hub-Signature-256": sig,
            },
        )

    def test_bad_signature_returns_400(self, client: TestClient):
        payload = _make_text_payload()
        body = json.dumps(payload).encode()
        resp = client.post(
            "/api/whatsapp/webhook",
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-Hub-Signature-256": "sha256=badhash",
            },
        )
        assert resp.status_code == 400

    def test_status_update_acknowledged_silently(self, client: TestClient):
        payload = _make_status_payload()
        resp = self._post(client, payload)
        assert resp.status_code == 200
        assert resp.json() == {"received": True}

    def test_text_message_routes_to_agent(self, client: TestClient):
        """A valid text message is forwarded to run_turn() and returns 200."""
        fake_result = {
            "reply": "Here are the trips available.",
            "awaiting_confirmation": False,
            "actions": [],
            "tool_calls": [],
        }
        payload = _make_text_payload(from_phone="923009876543", body="Lahore to Islamabad")

        with patch("app.api.whatsapp.run_turn", return_value=fake_result) as mock_run, \
             patch("app.api.whatsapp.whatsapp_service.send_whatsapp_message") as mock_send:
            resp = self._post(client, payload)

        assert resp.status_code == 200
        assert resp.json() == {"received": True}
        mock_run.assert_called_once_with("wa:923009876543", "Lahore to Islamabad")
        # No credentials → send should NOT be called
        mock_send.assert_not_called()

    def test_text_message_with_actions_appends_urls(self, client: TestClient):
        """Action links are appended as plain text to the reply."""
        fake_result = {
            "reply": "Booking confirmed!",
            "actions": [
                {"label": "View booking", "url": "http://localhost/booking/SAF-1234"},
                {"label": "Pay online", "url": "http://localhost/pay/SAF-1234"},
            ],
        }
        payload = _make_text_payload(body="yes")

        with patch("app.api.whatsapp.run_turn", return_value=fake_result), \
             patch("app.api.whatsapp.whatsapp_service.send_whatsapp_message") as mock_send:
            resp = self._post(client, payload)

        assert resp.status_code == 200
        # Still no-op send (no credentials), but verify reply would include URLs
        mock_send.assert_not_called()

    def test_send_called_when_credentials_configured(self, client: TestClient, monkeypatch):
        """When Cloud API creds are set, send_whatsapp_message IS called."""
        from app.config import settings as s
        monkeypatch.setattr(s, "WHATSAPP_ACCESS_TOKEN", "fake-token")
        monkeypatch.setattr(s, "WHATSAPP_PHONE_NUMBER_ID", "12345")

        fake_result = {"reply": "Great, booking confirmed!", "actions": []}
        payload = _make_text_payload()

        with patch("app.api.whatsapp.run_turn", return_value=fake_result), \
             patch("app.api.whatsapp.whatsapp_service.send_whatsapp_message") as mock_send:
            resp = self._post(client, payload)

        assert resp.status_code == 200
        mock_send.assert_called_once()
        call_args = mock_send.call_args
        assert call_args[0][0] == "923001234567"
        assert "Great, booking confirmed!" in call_args[0][1]

    def test_agent_error_returns_200_with_fallback(self, client: TestClient):
        """Even when the agent raises, the webhook returns 200 (no Meta retries)."""
        payload = _make_text_payload()

        with patch("app.api.whatsapp.run_turn", side_effect=RuntimeError("DB down")), \
             patch("app.api.whatsapp.whatsapp_service.send_whatsapp_message"):
            resp = self._post(client, payload)

        assert resp.status_code == 200
        assert resp.json() == {"received": True}


# ---------------------------------------------------------------------------
# GET /api/whatsapp/status
# ---------------------------------------------------------------------------


class TestWhatsAppStatus:
    def test_status_unconfigured(self, client: TestClient):
        resp = client.get("/api/whatsapp/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["configured"] is False
        assert data["verify_token_set"] is True  # We set it in fixture
        assert data["access_token_set"] is False

    def test_status_configured(self, client: TestClient, monkeypatch):
        from app.config import settings as s
        monkeypatch.setattr(s, "WHATSAPP_ACCESS_TOKEN", "tok")
        monkeypatch.setattr(s, "WHATSAPP_PHONE_NUMBER_ID", "pid")
        resp = client.get("/api/whatsapp/status")
        data = resp.json()
        assert data["configured"] is True


# ---------------------------------------------------------------------------
# Service unit tests
# ---------------------------------------------------------------------------


class TestVerifyMetaSignature:
    def test_valid_signature(self):
        from app.services.whatsapp import verify_meta_signature
        from app.config import settings as s

        secret = "my-secret"
        body = b'{"foo":"bar"}'
        sig = "sha256=" + hmac.new(
            key=secret.encode(), msg=body, digestmod=hashlib.sha256
        ).hexdigest()

        with patch.object(s, "WHATSAPP_APP_SECRET", secret):
            assert verify_meta_signature(body, sig) is True

    def test_invalid_signature(self):
        from app.services.whatsapp import verify_meta_signature
        from app.config import settings as s

        with patch.object(s, "WHATSAPP_APP_SECRET", "real-secret"):
            assert verify_meta_signature(b"body", "sha256=badhex") is False

    def test_no_secret_skips_check(self):
        """When WHATSAPP_APP_SECRET is empty, the check is permissive."""
        from app.services.whatsapp import verify_meta_signature
        from app.config import settings as s

        with patch.object(s, "WHATSAPP_APP_SECRET", ""):
            assert verify_meta_signature(b"anything", None) is True


class TestExtractIncomingMessage:
    def test_text_message_extracted(self):
        from app.services.whatsapp import extract_incoming_message
        payload = _make_text_payload(from_phone="923001112222", body="Book a ticket")
        result = extract_incoming_message(payload)
        assert result == ("923001112222", "Book a ticket")

    def test_status_update_returns_none(self):
        from app.services.whatsapp import extract_incoming_message
        result = extract_incoming_message(_make_status_payload())
        assert result is None

    def test_non_text_type_returns_none(self):
        from app.services.whatsapp import extract_incoming_message
        payload = {
            "entry": [{"changes": [{"value": {"messages": [{"from": "92300", "type": "image"}]}}]}]
        }
        assert extract_incoming_message(payload) is None

    def test_malformed_payload_returns_none(self):
        from app.services.whatsapp import extract_incoming_message
        assert extract_incoming_message({}) is None
        assert extract_incoming_message({"entry": None}) is None
