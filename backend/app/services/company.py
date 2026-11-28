"""Company profile and policy lookup (single-company system)."""

from __future__ import annotations

from app.config import settings
from app.db import get_conn
from app.errors import NotFoundError


def get_company_profile() -> dict:
    """Return company name and contact from settings."""
    return {
        "name": settings.COMPANY_NAME,
        "phone": settings.COMPANY_PHONE,
        "whatsapp": settings.COMPANY_WHATSAPP,
        "email": settings.COMPANY_EMAIL,
    }


def get_company_info(topic: str | None = None) -> dict:
    """
    Return company profile plus policy text.

    With no topic: list all available topics with their content.
    With a topic: return that topic's title and content.
    """
    profile = get_company_profile()

    with get_conn() as conn:
        if topic:
            row = conn.execute(
                "SELECT topic, title, content FROM company_info WHERE topic = %s",
                (topic.lower().strip(),),
            ).fetchone()
            if not row:
                raise NotFoundError(f"No policy found for topic '{topic}'")
            return {**profile, "topic": row["topic"], "title": row["title"], "content": row["content"]}

        rows = conn.execute(
            "SELECT topic, title, content FROM company_info ORDER BY topic"
        ).fetchall()
        return {
            **profile,
            "topics": [
                {"topic": r["topic"], "title": r["title"], "content": r["content"]}
                for r in rows
            ],
        }
