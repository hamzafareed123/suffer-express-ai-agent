"""Small, signed admin sessions for the single-operator demo dashboard."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time

from fastapi import HTTPException, Request, Response

from app.config import settings

ADMIN_COOKIE = "safarai_admin_session"
PASSWORD_ITERATIONS = 600_000


def hash_admin_password(password: str) -> str:
    """Return a PBKDF2-SHA256 password hash suitable for an environment variable."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PASSWORD_ITERATIONS
    ).hex()
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt}${digest}"


def verify_admin_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, raw_iterations, salt, expected = encoded_hash.split("$", 3)
        iterations = int(raw_iterations)
        if algorithm != "pbkdf2_sha256" or not 100_000 <= iterations <= 2_000_000:
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations
        ).hex()
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _session_secret() -> bytes:
    secret = settings.ADMIN_SESSION_SECRET.encode("utf-8")
    if len(secret) < 32:
        raise HTTPException(status_code=503, detail="Admin authentication is not configured")
    return secret


def set_admin_session(response: Response, username: str) -> None:
    expiry = int(time.time()) + settings.ADMIN_SESSION_TTL_MINUTES * 60
    payload = _b64(json.dumps({"username": username, "exp": expiry}, separators=(",", ":")).encode())
    signature = _b64(hmac.new(_session_secret(), payload.encode("ascii"), hashlib.sha256).digest())
    response.set_cookie(
        ADMIN_COOKIE,
        f"{payload}.{signature}",
        max_age=settings.ADMIN_SESSION_TTL_MINUTES * 60,
        httponly=True,
        secure=settings.ADMIN_SESSION_COOKIE_SECURE,
        samesite="strict",
        path="/",
    )


def clear_admin_session(response: Response) -> None:
    response.delete_cookie(
        ADMIN_COOKIE,
        httponly=True,
        secure=settings.ADMIN_SESSION_COOKIE_SECURE,
        samesite="strict",
        path="/",
    )


def require_admin(request: Request) -> str:
    token = request.cookies.get(ADMIN_COOKIE, "")
    try:
        payload, signature = token.split(".", 1)
        expected = _b64(hmac.new(_session_secret(), payload.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError("Invalid signature")
        decoded = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        username = decoded["username"]
        expires = int(decoded["exp"])
        if username != settings.ADMIN_USERNAME or expires <= int(time.time()):
            raise ValueError("Expired session")
    except HTTPException:
        raise
    except (ValueError, KeyError, TypeError, UnicodeDecodeError, binascii.Error, json.JSONDecodeError):
        raise HTTPException(status_code=401, detail="Admin session required") from None
    return username
