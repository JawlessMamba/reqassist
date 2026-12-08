"""Postgres connection pool. The backend connects with the service-role database user
(bypasses RLS), so every repository query MUST filter by the caller's org_id (spec §5.1)."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from psycopg import Connection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

from app.core.config import get_settings

_pool: ConnectionPool[Connection[DictRow]] | None = None
_lock = threading.Lock()


def _configure(conn: Connection[Any]) -> None:
    # prepare_threshold=None keeps us compatible with Supabase's transaction pooler too.
    conn.prepare_threshold = None


def get_pool() -> ConnectionPool[Connection[DictRow]]:
    global _pool
    if _pool is None:
        with _lock:
            if _pool is None:
                s = get_settings()
                _pool = ConnectionPool(
                    s.database_url,
                    min_size=1,
                    max_size=s.db_pool_max,
                    kwargs={"row_factory": dict_row, "autocommit": False, "connect_timeout": 10},
                    configure=_configure,
                    open=True,
                    timeout=30,
                )
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def transaction() -> Iterator[Connection[DictRow]]:
    """One connection, one transaction: commits on success, rolls back on any exception."""
    with get_pool().connection() as conn, conn.transaction():
        yield conn
