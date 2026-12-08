"""Apply database/migrations/*.sql to DATABASE_URL, in order, each file in its own transaction.

Applied files are recorded in app_meta.schema_migrations (a schema the Supabase Data API does not expose).
A database that already has the ReqAssist tables but no record (migrated by hand in the SQL editor) is
baselined: existing files are recorded as applied without running them again.

    uv run python -m scripts.migrate            # apply pending migrations
    uv run python -m scripts.migrate --status   # list applied and pending files
"""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg

from app.core.config import get_settings

MIGRATIONS = Path(__file__).resolve().parents[2] / "database" / "migrations"

SETUP = """
create schema if not exists app_meta;
revoke all on schema app_meta from public;
create table if not exists app_meta.schema_migrations (
  name text primary key,
  applied_at timestamptz not null default now()
);
"""


def main(argv: list[str]) -> int:
    files = sorted(MIGRATIONS.glob("*.sql"))
    with psycopg.connect(get_settings().database_url, connect_timeout=15) as conn:
        with conn.transaction():
            conn.execute(SETUP)
            applied = {r[0] for r in conn.execute("select name from app_meta.schema_migrations").fetchall()}
            has_schema = conn.execute("select to_regclass('public.projects') is not null").fetchone()
            if not applied and has_schema and has_schema[0]:
                for f in files:
                    conn.execute("insert into app_meta.schema_migrations (name) values (%s)", (f.name,))
                print(f"Baselined {len(files)} existing migrations (tables were already present).")
                applied = {f.name for f in files}

        pending = [f for f in files if f.name not in applied]
        if "--status" in argv:
            for f in files:
                print(("applied  " if f.name in applied else "pending  ") + f.name)
            return 0
        for f in pending:
            with conn.transaction():
                conn.execute(f.read_text(encoding="utf-8"))
                conn.execute("insert into app_meta.schema_migrations (name) values (%s)", (f.name,))
            print(f"applied  {f.name}")
        if not pending:
            print("Database is up to date.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
