"""File storage: Supabase Storage private bucket (server-side access only) or a local folder for dev/tests.
Path layout: {org_id}/{project_id}/{source_id}{ext} — random UUID names, never the user's filename."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Protocol

import httpx

from app.core.config import BACKEND_DIR, Settings, get_settings


class Storage(Protocol):
    def put(self, path: str, data: bytes, content_type: str) -> None: ...
    def get(self, path: str) -> bytes: ...
    def delete(self, paths: list[str]) -> None: ...


class SupabaseStorage:
    def __init__(self, url: str, service_key: str, bucket: str) -> None:
        self._bucket = bucket
        self._client = httpx.Client(
            base_url=f"{url}/storage/v1",
            headers={"Authorization": f"Bearer {service_key}", "apikey": service_key},
            timeout=httpx.Timeout(60.0, connect=10.0),
        )

    def put(self, path: str, data: bytes, content_type: str) -> None:
        resp = self._client.post(
            f"/object/{self._bucket}/{path}",
            content=data,
            headers={"Content-Type": content_type, "x-upsert": "true"},
        )
        resp.raise_for_status()

    def get(self, path: str) -> bytes:
        resp = self._client.get(f"/object/{self._bucket}/{path}")
        resp.raise_for_status()
        return resp.content

    def delete(self, paths: list[str]) -> None:
        if paths:
            resp = self._client.request("DELETE", f"/object/{self._bucket}", json={"prefixes": paths})
            resp.raise_for_status()


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self._root = root

    def _p(self, path: str) -> Path:
        full = (self._root / path).resolve()
        if not str(full).startswith(str(self._root.resolve())):
            raise ValueError("path escapes storage root")
        return full

    def put(self, path: str, data: bytes, content_type: str) -> None:
        p = self._p(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    def get(self, path: str) -> bytes:
        return self._p(path).read_bytes()

    def delete(self, paths: list[str]) -> None:
        for path in paths:
            self._p(path).unlink(missing_ok=True)


def delete_auth_user(user_id: str, settings: Settings | None = None) -> bool:
    """Remove the Supabase Auth user (Admin API, service-role key; server-side only). Returns False when
    skipped (tests / local storage mode without Supabase)."""
    s = settings or get_settings()
    if s.app_env == "test":
        return False
    resp = httpx.delete(
        f"{s.supabase_url}/auth/v1/admin/users/{user_id}",
        headers={"Authorization": f"Bearer {s.supabase_service_role_key}", "apikey": s.supabase_service_role_key},
        timeout=15.0,
    )
    if resp.status_code != 404:  # already gone is fine
        resp.raise_for_status()
    return True


_storage: Storage | None = None
_lock = threading.Lock()


def build_storage(settings: Settings) -> Storage:
    if settings.storage_backend == "local":
        return LocalStorage(BACKEND_DIR / ".local_storage")
    return SupabaseStorage(settings.supabase_url, settings.supabase_service_role_key, settings.storage_bucket)


def get_storage() -> Storage:
    global _storage
    if _storage is None:
        with _lock:
            if _storage is None:
                _storage = build_storage(get_settings())
    return _storage


def set_storage(storage: Storage | None) -> None:
    global _storage
    _storage = storage
