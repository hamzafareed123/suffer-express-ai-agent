"""Admin password hashing and signed-cookie checks."""

from __future__ import annotations

from http.cookies import SimpleCookie

import pytest
from fastapi import HTTPException
from fastapi.responses import Response
from starlette.requests import Request

from app import security
from app.config import settings


def request_with_cookie(token: str) -> Request:
    return Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/admin/session",
            "headers": [(b"cookie", f"{security.ADMIN_COOKIE}={token}".encode())],
        }
    )


def test_admin_password_hash_verifies_without_storing_plaintext():
    encoded = security.hash_admin_password("correct-horse-battery")

    assert encoded.startswith("pbkdf2_sha256$")
    assert "correct-horse-battery" not in encoded
    assert security.verify_admin_password("correct-horse-battery", encoded)
    assert not security.verify_admin_password("wrong-password", encoded)
    assert not security.verify_admin_password("anything", "invalid")


def test_signed_admin_session_and_tamper_rejection(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "ADMIN_SESSION_SECRET", "s" * 48)
    monkeypatch.setattr(settings, "ADMIN_USERNAME", "ops")
    monkeypatch.setattr(settings, "ADMIN_SESSION_TTL_MINUTES", 60)
    response = Response()

    security.set_admin_session(response, "ops")
    cookies = SimpleCookie()
    cookies.load(response.headers["set-cookie"])
    token = cookies[security.ADMIN_COOKIE].value

    assert require_admin(request_with_cookie(token)) == "ops"
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    with pytest.raises(HTTPException) as error:
        require_admin(request_with_cookie(tampered))
    assert error.value.status_code == 401


def require_admin(request: Request) -> str:
    return security.require_admin(request)
