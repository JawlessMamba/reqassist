"""analysis_runs repository."""

from __future__ import annotations

from typing import Any
from uuid import UUID

import psycopg

from app.core.errors import conflict
from app.db.types import Conn, jsonb
from app.schemas.api import RunOut

_COLS = """id, project_id, version, mode::text as mode, status::text as status, stage, provider, models,
  prompt_versions, tokens_in, tokens_out, llm_calls, latency_ms, stage_timings, counts, error, error_code,
  started_at, finished_at, created_at"""


def create_run(conn: Conn, org_id: UUID, project_id: UUID, user_id: UUID, mode: str) -> UUID:
    try:
        with conn.transaction():
            row = conn.execute(
                """insert into analysis_runs (org_id, project_id, created_by, version, mode, status, stage)
                   values (%s, %s, %s,
                     (select coalesce(max(version), 0) + 1 from analysis_runs where project_id = %s),
                     %s, 'queued', 'queued')
                   returning id""",
                (org_id, project_id, user_id, project_id, mode),
            ).fetchone()
    except psycopg.errors.UniqueViolation as exc:
        raise conflict("An analysis is already running for this project. Wait for it to finish.") from exc
    assert row
    return row["id"]  # type: ignore[no-any-return]


def get_run(conn: Conn, org_id: UUID, run_id: UUID) -> RunOut | None:
    row = conn.execute(
        f"select {_COLS} from analysis_runs where org_id = %s and id = %s",
        (org_id, run_id),
    ).fetchone()
    return RunOut(**row) if row else None


def list_runs(conn: Conn, org_id: UUID, project_id: UUID) -> list[RunOut]:
    rows = conn.execute(
        f"select {_COLS} from analysis_runs where org_id = %s and project_id = %s order by version desc",
        (org_id, project_id),
    ).fetchall()
    return [RunOut(**r) for r in rows]


def active_run(conn: Conn, org_id: UUID, project_id: UUID) -> RunOut | None:
    row = conn.execute(
        f"""select {_COLS} from analysis_runs where org_id = %s and project_id = %s
            and status in ('queued', 'running') limit 1""",
        (org_id, project_id),
    ).fetchone()
    return RunOut(**row) if row else None


def last_succeeded(conn: Conn, org_id: UUID, project_id: UUID) -> RunOut | None:
    row = conn.execute(
        f"""select {_COLS} from analysis_runs where org_id = %s and project_id = %s and status = 'succeeded'
            order by version desc limit 1""",
        (org_id, project_id),
    ).fetchone()
    return RunOut(**row) if row else None


def update_run(conn: Conn, run_id: UUID, fields: dict[str, Any]) -> None:
    json_cols = {"models", "prompt_versions", "stage_timings", "counts"}
    cols = list(fields)
    sets = ", ".join(f"{c} = %s" for c in cols)
    values = [jsonb(fields[c]) if c in json_cols else fields[c] for c in cols]
    conn.execute(f"update analysis_runs set {sets} where id = %s", [*values, run_id])


def fail_orphaned_runs(conn: Conn) -> int:
    """Background tasks die with the process: on startup, fail runs left queued/running."""
    res = conn.execute(
        """update analysis_runs set status = 'failed', error_code = 'INTERNAL',
             error = 'The server restarted during this analysis. Please run it again.', finished_at = now()
           where status in ('queued', 'running')"""
    )
    conn.execute(
        """update projects p set status = case when p.current_run_id is null then 'draft' else 'ready' end
           where p.status = 'analyzing'"""
    )
    return res.rowcount
