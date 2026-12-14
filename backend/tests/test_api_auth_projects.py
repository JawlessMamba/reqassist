"""Auth (spec §6.1 Spoofing), projects CRUD (US-03), cross-tenant isolation (US-02), audit (Repudiation)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import User, db_query, make_token


def test_health_is_public(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_missing_token_is_401(client: TestClient) -> None:
    r = client.get("/api/v1/me")
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "UNAUTHORIZED"


def test_tampered_token_is_401(client: TestClient, user: User) -> None:
    token = make_token(user.id)
    head, body, sig = token.split(".")
    tampered = f"{head}.{body}.{sig[:-4]}AAAA"
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401
    forged = make_token(user.id, secret="attacker-secret-attacker-secret-1234")
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_expired_wrong_audience_wrong_issuer_are_401(client: TestClient, user: User) -> None:
    for token in (
        make_token(user.id, exp_in=-600),
        make_token(user.id, aud="anon"),
        make_token(user.id, iss="https://evil.example/auth/v1"),
    ):
        assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_small_clock_skew_is_tolerated(client: TestClient, user: User) -> None:
    """A token "issued in the future" by a few seconds (server clock behind Supabase) still works."""
    ahead = make_token(user.id, iat_offset=30)
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {ahead}"}).status_code == 200
    far_ahead = make_token(user.id, iat_offset=600)
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {far_ahead}"}).status_code == 401


def test_me_returns_personal_org_and_usage(client: TestClient, user: User) -> None:
    r = client.get("/api/v1/me", headers=user.headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["user"]["id"] == user.id
    assert body["org"]["role"] == "owner"
    assert body["usage"]["analyses"] == 0
    assert body["usage"]["analyses_limit"] == 3


def test_project_crud_and_audit(client: TestClient, user: User) -> None:
    r = client.post("/api/v1/projects", json={"name": "  Food app ", "client_name": "Ali Foods"}, headers=user.headers)
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["name"] == "Food app" and p["status"] == "draft" and p["confidential"] is True

    r2 = client.post("/api/v1/projects", json={"name": "Second"}, headers=user.headers)
    listed = client.get("/api/v1/projects", headers=user.headers).json()
    assert next(x["name"] for x in listed) == "Second"  # newest first (US-03)

    r = client.patch(f"/api/v1/projects/{p['id']}", json={"name": "Renamed"}, headers=user.headers)
    assert r.json()["name"] == "Renamed"
    r = client.patch(f"/api/v1/projects/{p['id']}", json={"status": "archived"}, headers=user.headers)
    assert r.json()["status"] == "archived"
    assert all(x["id"] != p["id"] for x in client.get("/api/v1/projects", headers=user.headers).json())
    archived = client.get("/api/v1/projects?status=archived", headers=user.headers).json()
    assert [x["id"] for x in archived] == [p["id"]]

    assert client.get("/api/v1/projects?q=seco", headers=user.headers).json()[0]["id"] == r2.json()["id"]

    assert client.delete(f"/api/v1/projects/{p['id']}", headers=user.headers).status_code == 204
    assert client.get(f"/api/v1/projects/{p['id']}", headers=user.headers).status_code == 404
    actions = {row[0] for row in db_query("select action from audit_log where entity_id = %s", (p["id"],))}
    assert {"project.create", "project.archived", "project.delete"} <= actions


def test_validation_error_shape(client: TestClient, user: User) -> None:
    r = client.post("/api/v1/projects", json={"name": ""}, headers=user.headers)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_cross_tenant_access_is_404(client: TestClient, user: User, other_user: User) -> None:
    p = client.post("/api/v1/projects", json={"name": "A secret"}, headers=user.headers).json()
    src = client.post(
        f"/api/v1/projects/{p['id']}/sources/text",
        json={"title": "chat", "text": "We need a login page."},
        headers=user.headers,
    ).json()
    h = other_user.headers
    assert client.get(f"/api/v1/projects/{p['id']}", headers=h).status_code == 404
    assert client.patch(f"/api/v1/projects/{p['id']}", json={"name": "x"}, headers=h).status_code == 404
    assert client.delete(f"/api/v1/projects/{p['id']}", headers=h).status_code == 404
    assert client.get(f"/api/v1/projects/{p['id']}/sources", headers=h).status_code == 404
    assert client.get(f"/api/v1/projects/{p['id']}/spec", headers=h).status_code == 404
    assert client.patch(f"/api/v1/sources/{src['id']}", json={"title": "x"}, headers=h).status_code == 404
    assert client.delete(f"/api/v1/sources/{src['id']}", headers=h).status_code == 404
    assert client.post(f"/api/v1/projects/{p['id']}/analyze", json={"mode": "initial"}, headers=h).status_code == 404
    assert client.get(f"/api/v1/projects/{p['id']}/export?format=md", headers=h).status_code == 404
    assert client.get("/api/v1/projects", headers=h).json() == []
    # still intact for the owner
    assert client.get(f"/api/v1/projects/{p['id']}", headers=user.headers).json()["name"] == "A secret"
