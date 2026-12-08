"""Accounts: membership lookup, personal-org fallback, usage counters and audit log."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from app.db.types import Conn, jsonb


@dataclass(frozen=True)
class Membership:
    user_id: UUID
    org_id: UUID
    org_name: str
    role: str
    full_name: str | None


def get_membership(conn: Conn, user_id: str) -> Membership | None:
    row = conn.execute(
        """
        select m.user_id, m.org_id, o.name as org_name, m.role::text as role, p.full_name
        from organization_members m
        join organizations o on o.id = m.org_id
        left join profiles p on p.id = m.user_id
        where m.user_id = %s
        order by (m.role = 'owner') desc, m.created_at
        limit 1
        """,
        (user_id,),
    ).fetchone()
    return Membership(**row) if row else None


def create_personal_org(conn: Conn, user_id: str, display_name: str) -> None:
    """Fallback for users created before the sign-up trigger existed."""
    conn.execute(
        "insert into profiles (id, full_name) values (%s, %s) on conflict (id) do nothing", (user_id, display_name)
    )
    org = conn.execute(
        "insert into organizations (name, created_by) values (%s, %s) returning id",
        (f"{display_name}'s workspace"[:200], user_id),
    ).fetchone()
    assert org
    conn.execute(
        "insert into organization_members (org_id, user_id, role) values (%s, %s, 'owner') on conflict do nothing",
        (org["id"], user_id),
    )


# ---------------------------------------------------------------- usage
def usage_today(conn: Conn, org_id: UUID, user_id: UUID, day: date) -> dict[str, Any]:
    row = conn.execute(
        """select analyses, llm_calls, tokens_in, tokens_out, audio_seconds
           from usage_daily where org_id = %s and user_id = %s and day = %s""",
        (org_id, user_id, day),
    ).fetchone()
    return dict(row) if row else {"analyses": 0, "llm_calls": 0, "tokens_in": 0, "tokens_out": 0, "audio_seconds": 0}


def usage_month(conn: Conn, org_id: UUID, user_id: UUID, day: date) -> dict[str, int]:
    row = conn.execute(
        """select coalesce(sum(analyses), 0)::int as analyses,
                  coalesce(sum(tokens_in + tokens_out), 0)::int as tokens
           from usage_daily
           where org_id = %s and user_id = %s and date_trunc('month', day) = date_trunc('month', %s::date)""",
        (org_id, user_id, day),
    ).fetchone()
    assert row
    return {"analyses": row["analyses"], "tokens": row["tokens"]}


def try_consume_analysis(conn: Conn, org_id: UUID, user_id: UUID, day: date, limit: int) -> bool:
    """Atomically count one analysis if the user is under today's limit."""
    row = conn.execute(
        """
        insert into usage_daily (org_id, user_id, day, analyses) values (%s, %s, %s, 1)
        on conflict (org_id, user_id, day) do update
          set analyses = usage_daily.analyses + 1
          where usage_daily.analyses < %s
        returning analyses
        """,
        (org_id, user_id, day, limit),
    ).fetchone()
    return row is not None and limit > 0


def refund_analysis(conn: Conn, org_id: UUID, user_id: UUID, day: date) -> None:
    conn.execute(
        """update usage_daily set analyses = greatest(analyses - 1, 0)
           where org_id = %s and user_id = %s and day = %s""",
        (org_id, user_id, day),
    )


def add_usage(
    conn: Conn,
    org_id: UUID,
    user_id: UUID,
    day: date,
    *,
    llm_calls: int = 0,
    tokens_in: int = 0,
    tokens_out: int = 0,
    audio_seconds: float = 0.0,
) -> None:
    conn.execute(
        """
        insert into usage_daily (org_id, user_id, day, llm_calls, tokens_in, tokens_out, audio_seconds)
        values (%s, %s, %s, %s, %s, %s, %s)
        on conflict (org_id, user_id, day) do update set
          llm_calls = usage_daily.llm_calls + excluded.llm_calls,
          tokens_in = usage_daily.tokens_in + excluded.tokens_in,
          tokens_out = usage_daily.tokens_out + excluded.tokens_out,
          audio_seconds = usage_daily.audio_seconds + excluded.audio_seconds
        """,
        (org_id, user_id, day, llm_calls, tokens_in, tokens_out, audio_seconds),
    )


# ---------------------------------------------------------------- audit
def audit(
    conn: Conn,
    *,
    org_id: UUID | None,
    user_id: UUID | str | None,
    action: str,
    entity: str | None = None,
    entity_id: UUID | str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    conn.execute(
        """insert into audit_log (org_id, user_id, action, entity, entity_id, metadata)
           values (%s, %s, %s, %s, %s, %s)""",
        (org_id, user_id, action, entity, entity_id, jsonb(metadata or {})),
    )


def delete_org_data(conn: Conn, org_id: UUID) -> list[str]:
    """Account deletion: returns storage paths to remove; the org cascade deletes all rows."""
    rows = conn.execute(
        "select storage_path from sources where org_id = %s and storage_path is not null", (org_id,)
    ).fetchall()
    conn.execute("delete from organizations where id = %s", (org_id,))
    return [r["storage_path"] for r in rows]
