"""City name normalisation and fuzzy alias matching."""

from __future__ import annotations

import difflib
import re

# Canonical city names (must match seed data).
CITY_NAMES: list[str] = [
    "Islamabad",
    "Rawalpindi",
    "Lahore",
    "Karachi",
    "Peshawar",
    "Multan",
    "Faisalabad",
    "Quetta",
    "Hyderabad",
    "Sialkot",
    "Gujranwala",
    "Sukkur",
    "Bahawalpur",
    "Abbottabad",
    "Muzaffarabad",
    "Mirpur",
]

ALIASES: dict[str, str] = {
    "pindi": "Rawalpindi",
    "rwp": "Rawalpindi",
    "isb": "Islamabad",
    "isloo": "Islamabad",
    "lhr": "Lahore",
    "khi": "Karachi",
    "pesh": "Peshawar",
    "fsd": "Faisalabad",
    "lyallpur": "Faisalabad",
    "hyd": "Hyderabad",
    "sakhar": "Sukkur",
    "abbotabad": "Abbottabad",
    "muzafarabad": "Muzaffarabad",
    "mzd": "Muzaffarabad",
    "gujrawala": "Gujranwala",
}


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def normalize_city(text: str) -> str | None:
    """
    Normalise a free-text city name to a canonical city.

    Order: exact match -> alias -> fuzzy match (cutoff 0.8).
    Returns None if unknown.
    """
    if not text or not text.strip():
        return None

    cleaned = _clean(text)

    # Exact (case-insensitive)
    for name in CITY_NAMES:
        if name.lower() == cleaned:
            return name

    # Alias
    if cleaned in ALIASES:
        return ALIASES[cleaned]

    # Fuzzy against canonical names
    matches = difflib.get_close_matches(
        cleaned,
        [n.lower() for n in CITY_NAMES],
        n=1,
        cutoff=0.8,
    )
    if matches:
        matched_lower = matches[0]
        for name in CITY_NAMES:
            if name.lower() == matched_lower:
                return name

    return None
