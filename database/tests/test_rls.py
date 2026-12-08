"""RLS cross-tenant tests (spec §5.1, US-02).

Runs against a throwaway Postgres with supabase_shim.sql + all migrations applied.
Start it with:  docker compose up -d testdb
Then:           cd backend && uv run pytest ../database/tests -q
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
ADMIN_URL = os.environ.get("TEST_DATABASE_ADMIN_URL", "postgresql://postgres:postgres@localhost:54329/postgres")
DB_NAME = "reqassist_rls_test"


def _apply(conn: psycopg.Connection, path: Path) -> None:
    conn.execute(path.read_text(encoding="utf-8"))  # type: ignore[arg-type]


@pytest.fixture(scope="module")
def db_url() -> Iterator[str]:
    try:
        admin = psycopg.connect(ADMIN_URL, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("test Postgres not running (docker compose up -d testdb)")
    admin.execute(f"drop database if exists {DB_NAME} with (force)")  # type: ignore[arg-type]
    admin.execute(f"create database {DB_NAME}")  # type: ignore[arg-type]
    url = ADMIN_URL.rsplit("/", 1)[0] + "/" + DB_NAME
    with psycopg.connect(url, autocommit=True) as conn:
        _apply(conn, ROOT / "database" / "tests" / "supabase_shim.sql")
        for f in sorted((ROOT / "database" / "migrations").glob("*.sql")):
            _apply(conn, f)
    yield url
    admin.execute(f"drop database if exists {DB_NAME} with (force)")  # type: ignore[arg-type]
    admin.close()


def _new_user(conn: psycopg.Connection, email: str) -> tuple[uuid.UUID, uuid.UUID]:
    row = conn.execute("insert into auth.users (email) values (%s) returning id", (email,)).fetchone()
    assert row
    user_id = row[0]
    org = conn.execute(
        "select org_id from public.organization_members where user_id = %s and role = 'owner'", (user_id,)
    ).fetchone()
    assert org, "sign-up trigger must create a personal org with owner membership"
    return user_id, org[0]


@contextmanager
def as_user(url: str, user_id: uuid.UUID) -> Iterator[psycopg.Connection]:
    """Open a connection that behaves like a Supabase client signed in as user_id."""
    with psycopg.connect(url) as conn:
        conn.execute("set role authenticated")
        conn.execute("select set_config('request.jwt.claim.sub', %s, false)", (str(user_id),))
        yield conn


@pytest.fixture(scope="module")
def tenants(db_url: str) -> dict[str, uuid.UUID]:
    with psycopg.connect(db_url, autocommit=True) as conn:
        a_user, a_org = _new_user(conn, "a@example.test")
        b_user, b_org = _new_user(conn, "b@example.test")
        p = conn.execute(
            "insert into public.projects (org_id, created_by, name) values (%s, %s, 'A secret project') returning id",
            (a_org, a_user),
        ).fetchone()
        assert p
        conn.execute(
            "insert into public.sources (org_id, project_id, kind, title, raw_text, status)"
            " values (%s, %s, 'text', 'chat', 'client data', 'ready')",
            (a_org, p[0]),
        )
        conn.execute(
            "insert into public.requirements (org_id, project_id, code, type, title, statement)"
            " values (%s, %s, 'FR-001', 'functional', 't', 'The system shall do X.')",
            (a_org, p[0]),
        )
    return {"a_user": a_user, "a_org": a_org, "b_user": b_user, "b_org": b_org, "a_project": p[0]}


def test_signup_trigger_creates_profile_org_and_owner(db_url: str, tenants: dict[str, uuid.UUID]) -> None:
    with psycopg.connect(db_url) as conn:
        prof = conn.execute("select full_name from public.profiles where id = %s", (tenants["a_user"],)).fetchone()
        assert prof and prof[0] == "a"


def test_owner_sees_own_rows(db_url: str, tenants: dict[str, uuid.UUID]) -> None:
    with as_user(db_url, tenants["a_user"]) as conn:
        assert conn.execute("select count(*) from public.projects").fetchone() == (1,)
        assert conn.execute("select count(*) from public.sources").fetchone() == (1,)
        assert conn.execute("select count(*) from public.requirements").fetchone() == (1,)


@pytest.mark.parametrize("table", ["projects", "sources", "requirements", "organizations", "organization_members"])
def test_other_user_cannot_select(db_url: str, tenants: dict[str, uuid.UUID], table: str) -> None:
    with as_user(db_url, tenants["b_user"]) as conn:
        rows = conn.execute(
            f"select count(*) from public.{table} where {'id' if table == 'organizations' else 'org_id'} = %s",  # type: ignore[arg-type]
            (tenants["a_org"],),
        ).fetchone()
        assert rows == (0,)


def test_other_user_cannot_update_or_delete(db_url: str, tenants: dict[str, uuid.UUID]) -> None:
    with as_user(db_url, tenants["b_user"]) as conn:
        upd = conn.execute("update public.projects set name = 'pwned' where id = %s", (tenants["a_project"],))
        assert upd.rowcount == 0
        dele = conn.execute("delete from public.requirements where project_id = %s", (tenants["a_project"],))
        assert dele.rowcount == 0
        conn.commit()
    with psycopg.connect(db_url) as conn:
        assert conn.execute("select name from public.projects where id = %s", (tenants["a_project"],)).fetchone() == (
            "A secret project",
        )


def test_other_user_cannot_insert_into_foreign_org(db_url: str, tenants: dict[str, uuid.UUID]) -> None:
    with as_user(db_url, tenants["b_user"]) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute(
            "insert into public.projects (org_id, name) values (%s, 'sneaky')",
            (tenants["a_org"],),
        )


def test_member_role_cannot_delete_project(db_url: str, tenants: dict[str, uuid.UUID]) -> None:
    with psycopg.connect(db_url, autocommit=True) as conn:
        conn.execute(
            "insert into public.organization_members (org_id, user_id, role) values (%s, %s, 'member')",
            (tenants["a_org"], tenants["b_user"]),
        )
    try:
        with as_user(db_url, tenants["b_user"]) as conn:
            # as a member, B can now read A's project ...
            assert conn.execute(
                "select count(*) from public.projects where id = %s", (tenants["a_project"],)
            ).fetchone() == (1,)
            # ... but cannot delete it
            res = conn.execute("delete from public.projects where id = %s", (tenants["a_project"],))
            assert res.rowcount == 0
    finally:
        with psycopg.connect(db_url, autocommit=True) as conn:
            conn.execute(
                "delete from public.organization_members where org_id = %s and user_id = %s",
                (tenants["a_org"], tenants["b_user"]),
            )


def test_anon_cannot_read(db_url: str, tenants: dict[str, uuid.UUID]) -> None:
    with psycopg.connect(db_url) as conn:
        conn.execute("set role anon")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("select * from public.projects")
