"""Shared DB typing helpers."""

from __future__ import annotations

from typing import Any

from psycopg import Connection
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb

Conn = Connection[DictRow]


def jsonb(value: Any) -> Jsonb:
    return Jsonb(value)
