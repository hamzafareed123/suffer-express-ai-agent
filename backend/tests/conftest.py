"""Pytest fixtures against a real Postgres test database."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

# Ensure settings pick up .env before imports that create the pool
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql://safarai:safarai_dev_pw@localhost:5433/safarai_test",
)

from app.config import settings  # noqa: E402
from app.db import close_pool, get_conn, open_pool  # noqa: E402


SCHEMA_PATH = Path(__file__).resolve().parents[1] / "db" / "schema.sql"


def _ensure_test_db():
    """Create safarai_test if missing, then apply schema."""
    admin_url = settings.DATABASE_URL.rsplit("/", 1)[0] + "/postgres"
    # Prefer connecting to main safarai to create test DB
    from psycopg import connect

    with connect(admin_url, autocommit=True) as conn:
        row = conn.execute(
            "SELECT 1 FROM pg_database WHERE datname = 'safarai_test'"
        ).fetchone()
        if not row:
            conn.execute("CREATE DATABASE safarai_test")

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with connect(settings.TEST_DATABASE_URL, autocommit=True) as conn:
        # Drop and recreate tables for a clean schema
        conn.execute(
            """
            DROP TABLE IF EXISTS payment_webhook_events, payments, email_outbox, seats, bookings, trips, routes, terminals, company_info, cities CASCADE
            """
        )
        conn.execute(schema_sql)


@pytest.fixture(scope="session", autouse=True)
def _db_session():
    _ensure_test_db()
    close_pool()
    open_pool(settings.TEST_DATABASE_URL)
    yield
    close_pool()


@pytest.fixture(autouse=True)
def _clean_tables():
    """Truncate between tests; leave schema intact."""
    with get_conn() as conn:
        conn.execute(
            "TRUNCATE payment_webhook_events, payments, seats, bookings, trips, routes, terminals, company_info, cities RESTART IDENTITY CASCADE"
        )
        conn.commit()
    yield


@pytest.fixture(autouse=True)
def _disable_external_email_during_tests(monkeypatch):
    """Tests must never deliver mail using credentials from a developer .env."""
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "")
    monkeypatch.setattr(settings, "SMTP_USERNAME", "")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")
    monkeypatch.setattr(settings, "DEMO_PAYMENTS_ENABLED", False)
    monkeypatch.setattr(settings, "PAYMENT_PROVIDER", "safepay")
    monkeypatch.setattr(settings, "SAFEPAY_MERCHANT_API_KEY", "")
    monkeypatch.setattr(settings, "SAFEPAY_SECRET_KEY", "")
    monkeypatch.setattr(settings, "SAFEPAY_WEBHOOK_SECRET", "")
    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "")
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "")
