"""Storage interface for receipt PDFs. Local now; GCS in Phase 2."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.config import settings


class Storage(Protocol):
    def save(self, name: str, data: bytes) -> str:
        """Persist bytes under name; return a path/key."""
        ...

    def url(self, name: str) -> str:
        """Return a public URL for the stored object."""
        ...


class LocalStorage:
    """Write receipts to RECEIPTS_DIR on disk."""

    def __init__(self, base_dir: str | None = None, public_base: str | None = None):
        self.base_dir = Path(base_dir or settings.RECEIPTS_DIR)
        self.public_base = (public_base or settings.PUBLIC_BASE_URL).rstrip("/")
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def save(self, name: str, data: bytes) -> str:
        path = self.base_dir / name
        path.write_bytes(data)
        return str(path)

    def url(self, name: str) -> str:
        return f"{self.public_base}/receipts/{name}"


def get_storage() -> LocalStorage:
    return LocalStorage()
