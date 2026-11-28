"""Postgres connection pool helpers."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator, Iterator

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.config import settings

pool: ConnectionPool | None = None


def open_pool(conninfo: str | None = None) -> ConnectionPool:
    """Open the module-level connection pool (idempotent)."""
    global pool
    if pool is not None:
        return pool
    pool = ConnectionPool(
        conninfo=conninfo or settings.DATABASE_URL,
        kwargs={"row_factory": dict_row},
        min_size=1,
        max_size=10,
        open=True,
    )
    return pool


def close_pool() -> None:
    """Close the module-level pool if open."""
    global pool
    if pool is not None:
        pool.close()
        pool = None


@contextmanager
def get_conn() -> Iterator:
    """Yield a connection from the pool."""
    if pool is None:
        open_pool()
    assert pool is not None
    with pool.connection() as conn:
        yield conn


def check_db() -> bool:
    """Return True if the database accepts a simple query."""
    try:
        with get_conn() as conn:
            conn.execute("SELECT 1")
        return True
    except Exception:
        return False
