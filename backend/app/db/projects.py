"""Projects and sources repositories. Every query is scoped by org_id."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from app.db.types import Conn
from app.schemas.api import ProjectCounts, ProjectOut, SourceOut

_PROJECT_COLS = """
  p.id, p.name, p.client_name, p.description, p.status::text as status, p.confidential, p.current_run_id,
  p.created_at, p.updated_at,
  (select count(*) from sources s where s.project_id = p.id)::int as c_sources,
  (select count(*) from requirements r where r.project_id = p.id and r.deleted_at is null)::int as c_requirements,
  (select count(*) from user_stories u where u.project_id = p.id)::int as c_stories,
  (select count(*) from issues i where i.project_id = p.id and i.status = 'open')::int as c_open_issues,
  (select count(*) from clarifying_questions q where q.project_id = p.id and q.status = 'open')::int as c_open_questions
"""


def _project(row: dict[str, Any]) -> ProjectOut:
    counts = ProjectCounts(
        sources=row.pop("c_sources"),
        requirements=row.pop("c_requirements"),
        stories=row.pop("c_stories"),
        open_issues=row.pop("c_open_issues"),
        open_questions=row.pop("c_open_questions"),
    )
    return ProjectOut(**row, counts=counts)


def list_projects(conn: Conn, org_id: UUID, status: str | None, q: str | None) -> list[ProjectOut]:
    sql = f"select {_PROJECT_COLS} from projects p where p.org_id = %s"
    params: list[Any] = [org_id]
    if status:
        sql += " and p.status = %s"
        params.append(status)
    else:
        sql += " and p.status <> 'archived'"
    if q:
        sql += " and (p.name ilike %s or p.client_name ilike %s)"
        like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        params += [like, like]
    sql += " order by p.updated_at desc limit 500"
    return [_project(dict(r)) for r in conn.execute(sql, params).fetchall()]


def get_project(conn: Conn, org_id: UUID, project_id: UUID, *, for_update: bool = False) -> ProjectOut | None:
    sql = f"select {_PROJECT_COLS} from projects p where p.org_id = %s and p.id = %s"
    if for_update:
        sql += " for update of p"
    row = conn.execute(sql, (org_id, project_id)).fetchone()
    return _project(dict(row)) if row else None


def create_project(
    conn: Conn,
    org_id: UUID,
    user_id: UUID,
    name: str,
    client_name: str | None,
    description: str | None,
    confidential: bool,
) -> UUID:
    row = conn.execute(
        """insert into projects (org_id, created_by, name, client_name, description, confidential)
           values (%s, %s, %s, %s, %s, %s) returning id""",
        (org_id, user_id, name, client_name, description, confidential),
    ).fetchone()
    assert row
    return row["id"]  # type: ignore[no-any-return]


def update_project(conn: Conn, org_id: UUID, project_id: UUID, fields: dict[str, Any]) -> bool:
    allowed = {"name", "client_name", "description", "confidential", "status", "overview", "current_run_id"}
    cols = [k for k in fields if k in allowed]
    if not cols:
        return True
    sets = ", ".join(f"{c} = %s" for c in cols)
    res = conn.execute(
        f"update projects set {sets}, updated_at = now() where org_id = %s and id = %s",
        [*(fields[c] for c in cols), org_id, project_id],
    )
    return res.rowcount > 0


def touch_project(conn: Conn, org_id: UUID, project_id: UUID) -> None:
    conn.execute("update projects set updated_at = now() where org_id = %s and id = %s", (org_id, project_id))


def get_overview(conn: Conn, org_id: UUID, project_id: UUID) -> dict[str, Any] | None:
    row = conn.execute("select overview from projects where org_id = %s and id = %s", (org_id, project_id)).fetchone()
    return row["overview"] if row else None


def delete_project(conn: Conn, org_id: UUID, project_id: UUID) -> list[str]:
    rows = conn.execute(
        "select storage_path from sources where org_id = %s and project_id = %s and storage_path is not null",
        (org_id, project_id),
    ).fetchall()
    conn.execute("delete from projects where org_id = %s and id = %s", (org_id, project_id))
    return [r["storage_path"] for r in rows]


# ---------------------------------------------------------------- sources
_SOURCE_COLS = """id, project_id, kind::text as kind, title, mime_type, size_bytes, char_count, language, included,
  status::text as status, error, raw_text, audio_seconds, storage_path, created_at, updated_at"""


def _source(row: dict[str, Any]) -> SourceOut:
    row.pop("storage_path", None)
    text = row.get("raw_text") or ""
    row["word_count"] = len(text.split())
    if row.get("audio_seconds") is not None:
        row["audio_seconds"] = float(row["audio_seconds"])
    return SourceOut(**row)


def list_sources(conn: Conn, org_id: UUID, project_id: UUID) -> list[SourceOut]:
    rows = conn.execute(
        f"select {_SOURCE_COLS} from sources where org_id = %s and project_id = %s order by created_at",
        (org_id, project_id),
    ).fetchall()
    return [_source(dict(r)) for r in rows]


def get_source(conn: Conn, org_id: UUID, source_id: UUID) -> SourceOut | None:
    row = conn.execute(
        f"select {_SOURCE_COLS} from sources where org_id = %s and id = %s",
        (org_id, source_id),
    ).fetchone()
    return _source(dict(row)) if row else None


def get_source_storage(conn: Conn, org_id: UUID, source_id: UUID) -> tuple[UUID, str | None] | None:
    row = conn.execute(
        "select project_id, storage_path from sources where org_id = %s and id = %s", (org_id, source_id)
    ).fetchone()
    return (row["project_id"], row["storage_path"]) if row else None


def create_source(conn: Conn, org_id: UUID, project_id: UUID, **fields: Any) -> UUID:
    cols = ["org_id", "project_id", *fields.keys()]
    placeholders = ", ".join(["%s"] * len(cols))
    row = conn.execute(
        f"insert into sources ({', '.join(cols)}) values ({placeholders}) returning id",
        [org_id, project_id, *fields.values()],
    ).fetchone()
    assert row
    return row["id"]  # type: ignore[no-any-return]


def update_source(conn: Conn, org_id: UUID, source_id: UUID, fields: dict[str, Any]) -> bool:
    allowed = {
        "title",
        "raw_text",
        "char_count",
        "language",
        "included",
        "status",
        "error",
        "storage_path",
        "audio_seconds",
        "size_bytes",
        "mime_type",
    }
    cols = [k for k in fields if k in allowed]
    if not cols:
        return True
    sets = ", ".join(f"{c} = %s" for c in cols)
    res = conn.execute(
        f"update sources set {sets} where org_id = %s and id = %s",
        [*(fields[c] for c in cols), org_id, source_id],
    )
    return res.rowcount > 0


def delete_source(conn: Conn, org_id: UUID, source_id: UUID) -> bool:
    return conn.execute("delete from sources where org_id = %s and id = %s", (org_id, source_id)).rowcount > 0


def ready_sources(conn: Conn, org_id: UUID, project_id: UUID, since: Any = None) -> list[dict[str, Any]]:
    sql = """select id, title, raw_text, created_at, updated_at from sources
             where org_id = %s and project_id = %s and included and status = 'ready'
               and coalesce(char_length(raw_text), 0) > 0"""
    params: list[Any] = [org_id, project_id]
    if since is not None:
        sql += " and (created_at > %s or updated_at > %s)"
        params += [since, since]
    sql += " order by created_at"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]
