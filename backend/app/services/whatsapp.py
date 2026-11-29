"""WhatsApp Cloud API service helpers.

Handles:
- HMAC-SHA256 webhook signature verification (Meta Cloud API)
- Parsing incoming webhook payloads → (phone, text) tuples
- Sending plain-text replies via the Graph API

All network calls use ``httpx`` (already a project dependency).
When credentials are absent the send helper is a no-op so local
development and CI still work without real WhatsApp access.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
from typing import Optional

import httpx

from app.config import settings

logger = logging.getLogger("safar_express.whatsapp")

# WhatsApp text limit (characters)
_WA_TEXT_LIMIT = 4096

# Markdown patterns that WhatsApp renders as plain text anyway.
# Strip ** bold markers so the message looks clean on WhatsApp.
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


# ---------------------------------------------------------------------------
# Signature verification
# ---------------------------------------------------------------------------


def verify_meta_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    """Return True when the ``X-Hub-Signature-256`` header is valid.

    Meta sends ``sha256=<hex>`` in that header.  If ``WHATSAPP_APP_SECRET`` is
    not configured the check is skipped (permissive for dev/test).
    """
    if not settings.WHATSAPP_APP_SECRET:
        logger.debug("WHATSAPP_APP_SECRET not set — skipping signature check")
        return True

    if not signature_header:
        return False

    if not signature_header.startswith("sha256="):
        return False

    expected = hmac.new(
        key=settings.WHATSAPP_APP_SECRET.encode(),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()

    received = signature_header.removeprefix("sha256=")
    return hmac.compare_digest(expected, received)


# ---------------------------------------------------------------------------
# Payload parsing
# ---------------------------------------------------------------------------


def extract_incoming_message(payload: dict) -> Optional[tuple[str, str]]:
    """Parse a Meta Cloud API webhook payload.

    Returns ``(from_phone, text_body)`` for inbound text messages, or
    ``None`` for status updates, non-text messages, and malformed payloads.

    The Meta payload structure::

        {
          "object": "whatsapp_business_account",
          "entry": [{
            "changes": [{
              "value": {
                "messages": [{"from": "923...", "type": "text", "text": {"body": "..."}}],
                "statuses": [...]
              }
            }]
          }]
        }
    """
    try:
        entries = payload.get("entry") or []
        for entry in entries:
            changes = entry.get("changes") or []
            for change in changes:
                value = change.get("value") or {}
                messages = value.get("messages") or []
                for msg in messages:
                    if msg.get("type") != "text":
                        # Ignore images, audio, reactions, etc.
                        logger.debug("Ignoring non-text WhatsApp message type: %s", msg.get("type"))
                        continue
                    from_phone: str = msg["from"]  # e.g. "923001234567"
                    body: str = (msg.get("text") or {}).get("body", "").strip()
                    if from_phone and body:
                        return from_phone, body
    except (KeyError, TypeError, AttributeError):
        logger.exception("Failed to parse WhatsApp webhook payload")

    return None


# ---------------------------------------------------------------------------
# Message sending
# ---------------------------------------------------------------------------


def _clean_for_whatsapp(text: str) -> str:
    """Strip markdown and enforce WhatsApp character limit."""
    # Remove **bold** markers
    text = _BOLD_RE.sub(r"\1", text)
    # Trim to WhatsApp text limit
    if len(text) > _WA_TEXT_LIMIT:
        text = text[: _WA_TEXT_LIMIT - 3] + "..."
    return text.strip()


def send_whatsapp_message(to_phone: str, text: str) -> dict:
    """Send a plain-text WhatsApp message via Meta Cloud API.

    Args:
        to_phone: Recipient phone number in E.164 without the ``+`` prefix
                  (e.g. ``"923001234567"``).
        text: Message body (will be cleaned and truncated automatically).

    Returns:
        Parsed JSON response from the Graph API, or an empty dict when
        credentials are not configured.

    Raises:
        httpx.HTTPStatusError: When the Graph API returns a non-2xx status.
    """
    if not settings.whatsapp_cloud_configured:
        logger.info(
            "WhatsApp not configured — skipping send to %s: %.80s…", to_phone, text
        )
        return {}

    cleaned = _clean_for_whatsapp(text)
    url = (
        f"https://graph.facebook.com/{settings.WHATSAPP_GRAPH_API_VERSION}"
        f"/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    )
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "recipient_type": "individual",
        "to": to_phone,
        "type": "text",
        "text": {"preview_url": False, "body": cleaned},
    }

    logger.info("Sending WhatsApp message to %s", to_phone)
    response = httpx.post(url, json=payload, headers=headers, timeout=15)
    response.raise_for_status()
    return response.json()
