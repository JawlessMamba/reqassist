"""Test setup: a fresh Postgres database (Supabase shim + migrations), HS256 test tokens, local storage,
and a fake LLM router. Needs `docker compose up -d testdb`."""

from __future__ import annotations

import os
import time
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import jwt
import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
ADMIN_URL = os.environ.get("TEST_DATABASE_ADMIN_URL", "postgresql://postgres:postgres@localhost:54329/postgres")
DB_NAME = "reqassist_api_test"
DB_URL = ADMIN_URL.rsplit("/", 1)[0] + "/" + DB_NAME
SUPABASE_URL = "http://supabase.test"
JWT_SECRET = "test-secret-that-is-long-enough-for-hs256"

os.environ.update(
    {
        "APP_ENV": "test",
        "SUPABASE_URL": SUPABASE_URL,
        "SUPABASE_SERVICE_ROLE_KEY": "service-role-test-key",
        "SUPABASE_JWT_SECRET": JWT_SECRET,
        "DATABASE_URL": DB_URL,
        "GROQ_API_KEY": "gsk_test_not_real",
        "GEMINI_API_KEY": "",
        "STORAGE_BACKEND": "local",
        "DAILY_ANALYSIS_LIMIT": "3",
        "RATE_LIMIT_PER_MINUTE": "10000",
        "UPLOAD_RATE_LIMIT_PER_MINUTE": "10000",
        "LOG_LEVEL": "WARNING",
    }
)

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db import pool  # noqa: E402
from app.db.storage import LocalStorage, set_storage  # noqa: E402
from app.llm.factory import set_router  # noqa: E402
from app.llm.limiter import ModelLimiter  # noqa: E402
from app.llm.router import LLMRouter  # noqa: E402
from app.main import create_app  # noqa: E402
from tests.fakes import FakeChat, fake_transcriber  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def database() -> Iterator[None]:
    try:
        admin = psycopg.connect(ADMIN_URL, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError:
        pytest.exit("Test Postgres is not running. Start it with: docker compose up -d testdb", returncode=2)
    admin.execute(f"drop database if exists {DB_NAME} with (force)")  # type: ignore[arg-type]
    admin.execute(f"create database {DB_NAME}")  # type: ignore[arg-type]
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute((ROOT / "database/tests/supabase_shim.sql").read_text(encoding="utf-8"))  # type: ignore[arg-type]
        for f in sorted((ROOT / "database/migrations").glob("*.sql")):
            conn.execute(f.read_text(encoding="utf-8"))  # type: ignore[arg-type]
    get_settings.cache_clear()
    yield
    pool.close_pool()
    admin.execute(f"drop database if exists {DB_NAME} with (force)")  # type: ignore[arg-type]
    admin.close()


@pytest.fixture
def fake_llm() -> Iterator[FakeChat]:
    chat = FakeChat()
    router = LLMRouter(
        groq=chat,
        large_models=["large-a", "large-b"],
        small_models=["small-a"],
        limiter=ModelLimiter(1_000_000, 10_000, sleep=lambda _: None),
        sleep=lambda _: None,
        transcriber=fake_transcriber,
    )
    set_router(router)
    yield chat
    set_router(None)


@pytest.fixture(autouse=True)
def local_storage(tmp_path: Path) -> Iterator[None]:
    set_storage(LocalStorage(tmp_path / "storage"))
    yield
    set_storage(None)


@pytest.fixture
def client(fake_llm: FakeChat) -> Iterator[TestClient]:
    with TestClient(create_app(recover_runs=False)) as c:
        yield c


def make_token(
    user_id: str,
    *,
    email: str = "u@test.dev",
    exp_in: int = 3600,
    secret: str = JWT_SECRET,
    aud: str = "authenticated",
    iss: str | None = None,
    iat_offset: int = 0,
) -> str:
    now = int(time.time())
    claims: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "aud": aud,
        "iss": iss or f"{SUPABASE_URL}/auth/v1",
        "iat": now + iat_offset,
        "exp": now + exp_in,
        "role": "authenticated",
        "user_metadata": {"full_name": "Test User"},
    }
    return jwt.encode(claims, secret, algorithm="HS256")


class User:
    def __init__(self, user_id: str, email: str) -> None:
        self.id = user_id
        self.email = email
        self.headers = {"Authorization": f"Bearer {make_token(user_id, email=email)}"}


def new_user() -> User:
    email = f"{uuid.uuid4().hex[:10]}@test.dev"
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        row = conn.execute(
            "insert into auth.users (email, raw_user_meta_data) values (%s, %s) returning id",
            (email, '{"full_name": "Test User"}'),
        ).fetchone()
    assert row
    return User(str(row[0]), email)


@pytest.fixture
def user() -> User:
    return new_user()


@pytest.fixture
def other_user() -> User:
    return new_user()


def db_query(sql: str, params: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        cur = conn.execute(sql, params)  # type: ignore[arg-type]
        return cur.fetchall() if cur.description else []
