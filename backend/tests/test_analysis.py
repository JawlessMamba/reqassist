"""Analysis end-to-end with the fake LLM: US-09..US-13, quota (US-19), concurrency, exports (US-17/18)."""

from __future__ import annotations

import csv
import io

from fastapi.testclient import TestClient

from app.llm.base import ProviderError
from tests.conftest import User, db_query
from tests.fakes import BRIEF, FakeChat


def _project_with_source(client: TestClient, user: User, confidential: bool = True) -> str:
    pid = str(
        client.post(
            "/api/v1/projects", json={"name": "Food app", "confidential": confidential}, headers=user.headers
        ).json()["id"]
    )
    client.post(f"/api/v1/projects/{pid}/sources/text", json={"title": "WhatsApp", "text": BRIEF}, headers=user.headers)
    return pid


def _analyze(client: TestClient, user: User, pid: str, mode: str = "initial") -> dict[str, object]:
    r = client.post(f"/api/v1/projects/{pid}/analyze", json={"mode": mode}, headers=user.headers)
    assert r.status_code == 202, r.text
    run = client.get(f"/api/v1/runs/{r.json()['run_id']}", headers=user.headers).json()
    return dict(run)


def test_analyze_requires_a_source(client: TestClient, user: User) -> None:
    pid = client.post("/api/v1/projects", json={"name": "Empty"}, headers=user.headers).json()["id"]
    r = client.post(f"/api/v1/projects/{pid}/analyze", json={"mode": "initial"}, headers=user.headers)
    assert r.status_code == 422


def test_full_analysis_produces_package(client: TestClient, user: User, fake_llm: FakeChat) -> None:
    pid = _project_with_source(client, user)
    run = _analyze(client, user, pid)
    assert run["status"] == "succeeded", run
    assert run["version"] == 1 and run["llm_calls"] > 0 and run["tokens_in"] > 0
    assert set(run["prompt_versions"]) >= {"extract", "classify", "stories", "overview", "system"}  # type: ignore[arg-type]

    spec = client.get(f"/api/v1/projects/{pid}/spec", headers=user.headers).json()
    assert spec["project"]["status"] == "ready" and spec["overview"]["summary"]
    codes = [r["code"] for r in spec["requirements"]]
    assert codes == ["FR-001", "FR-002", "FR-003", "FR-004", "NFR-001"]
    by_code = {r["code"]: r for r in spec["requirements"]}
    # US-10: quotes verified against the source; unsupported quote -> Inferred
    jazz = next(r for r in spec["requirements"] if "JazzCash" in r["statement"])
    assert jazz["inferred"] is False and jazz["source_refs"][0]["source_title"] == "WhatsApp"
    ai = next(r for r in spec["requirements"] if "AI assistant" in r["statement"])
    assert ai["inferred"] is True
    # stories: every FR has 1-3 stories with 2-5 criteria; NFR gets criteria on the requirement
    for code in ("FR-001", "FR-002", "FR-003", "FR-004"):
        stories = [s for s in spec["stories"] if s["requirement_code"] == code]
        assert 1 <= len(stories) <= 3
        assert all(2 <= len(s["acceptance_criteria"]) <= 5 for s in stories)
    assert by_code["NFR-001"]["acceptance_criteria"]
    # US-11: "fast" flagged with a measurable suggestion
    amb = [i for i in spec["issues"] if i["kind"] == "ambiguity"]
    assert any("NFR-001" in i["requirement_codes"] and "2 seconds" in i["suggestion"] for i in amb)
    # US-12: questions ordered high -> low and linked to an issue
    qs = spec["questions"]
    assert [q["priority"] for q in qs] == ["high", "medium"] and qs[0]["issue_id"] is not None
    me = client.get("/api/v1/me", headers=user.headers).json()
    assert me["usage"]["analyses"] == 1 and me["usage"]["tokens_in"] > 0


def test_refine_keeps_user_edits(client: TestClient, user: User) -> None:
    pid = _project_with_source(client, user)
    _analyze(client, user, pid)
    spec = client.get(f"/api/v1/projects/{pid}/spec", headers=user.headers).json()
    # refine needs an answer first
    r = client.post(f"/api/v1/projects/{pid}/analyze", json={"mode": "refine"}, headers=user.headers)
    assert r.status_code == 422
    edited = spec["requirements"][1]
    r = client.patch(
        f"/api/v1/requirements/{edited['id']}", json={"statement": "My own wording."}, headers=user.headers
    )
    assert r.json()["user_edited"] is True
    q = spec["questions"][0]
    r = client.patch(f"/api/v1/questions/{q['id']}", json={"answer": "sirf Android"}, headers=user.headers)
    assert r.json()["status"] == "answered"

    run = _analyze(client, user, pid, mode="refine")
    assert run["status"] == "succeeded", run
    assert run["counts"]["added"] == 1  # type: ignore[index]
    after = client.get(f"/api/v1/projects/{pid}/spec", headers=user.headers).json()
    kept = next(r for r in after["requirements"] if r["id"] == edited["id"])
    assert kept["statement"] == "My own wording."  # US-13: never overwritten
    assert kept["ai_suggestion"] == "The system shall overwrite the analyst edit."
    assert any(
        r["statement"] == "The system shall run on Android." and r["run_id"] == run["id"] for r in after["requirements"]
    )
    assert any(i["status"] == "resolved" for i in after["issues"])
    assert len(client.get(f"/api/v1/projects/{pid}/runs", headers=user.headers).json()) == 2


def test_daily_quota(client: TestClient, user: User) -> None:
    pid = _project_with_source(client, user)
    for _ in range(3):
        assert _analyze(client, user, pid)["status"] == "succeeded"
    r = client.post(f"/api/v1/projects/{pid}/analyze", json={"mode": "initial"}, headers=user.headers)
    assert r.status_code == 429 and r.json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert "resets_at" in r.json()["error"]["details"]


def test_second_concurrent_run_is_409(client: TestClient, user: User) -> None:
    pid = _project_with_source(client, user)
    org = db_query("select org_id from projects where id = %s", (pid,))[0][0]
    db_query(
        "insert into analysis_runs (org_id, project_id, version, status) values (%s, %s, 99, 'running')",
        (org, pid),
    )
    r = client.post(f"/api/v1/projects/{pid}/analyze", json={"mode": "initial"}, headers=user.headers)
    assert r.status_code == 409


def test_confidential_project_never_falls_back(client: TestClient, user: User, fake_llm: FakeChat) -> None:
    gemini = FakeChat(name="gemini", trains_on_data=True)
    from app.llm.factory import get_router

    router = get_router()
    router.gemini, router.gemini_model = gemini, "gemini-test"
    fake_llm.errors = [ProviderError("down", kind="exhausted", status=429)] * 10
    pid = _project_with_source(client, user, confidential=True)
    fake_llm.errors = [ProviderError("down", kind="exhausted", status=429)] * 10
    run = _analyze(client, user, pid)
    assert run["status"] == "failed" and run["error_code"] == "PROVIDER_UNAVAILABLE"
    assert "confidential" in str(run["error"])
    assert gemini.calls == []  # US-20
    spec = client.get(f"/api/v1/projects/{pid}/spec", headers=user.headers).json()
    assert spec["requirements"] == [] and spec["project"]["status"] == "draft"
    assert client.get("/api/v1/me", headers=user.headers).json()["usage"]["analyses"] == 0  # refunded


def test_failed_run_keeps_previous_version(client: TestClient, user: User, fake_llm: FakeChat) -> None:
    pid = _project_with_source(client, user)
    first = _analyze(client, user, pid)
    fake_llm.raw = ["not json", "still not json"]  # extract + repair fail -> LLM_OUTPUT_INVALID
    second = _analyze(client, user, pid)
    assert second["status"] == "failed" and second["error_code"] == "LLM_OUTPUT_INVALID"
    spec = client.get(f"/api/v1/projects/{pid}/spec", headers=user.headers).json()
    assert spec["current_run"]["id"] == first["id"] and len(spec["requirements"]) == 5


def test_manual_edit_add_delete_and_review(client: TestClient, user: User) -> None:
    pid = _project_with_source(client, user)
    _analyze(client, user, pid)
    r = client.post(
        f"/api/v1/projects/{pid}/requirements",
        headers=user.headers,
        json={"type": "constraint", "title": "Budget", "statement": "The project must cost under 5 lakh."},
    )
    assert r.status_code == 201 and r.json()["code"] == "CON-001" and r.json()["manual"] is True
    spec = client.get(f"/api/v1/projects/{pid}/spec", headers=user.headers).json()
    fr = spec["requirements"][0]
    assert (
        client.patch(
            f"/api/v1/requirements/{fr['id']}", json={"review_status": "rejected"}, headers=user.headers
        ).json()["user_edited"]
        is False
    )
    story = spec["stories"][0]
    r = client.patch(
        f"/api/v1/stories/{story['id']}",
        headers=user.headers,
        json={
            "acceptance_criteria": [
                {"given": "g", "when": "w", "then": "t"},
                {"given": "g2", "when": "w2", "then": "t2"},
            ]
        },
    )
    assert r.json()["user_edited"] is True and len(r.json()["acceptance_criteria"]) == 2
    r = client.post(f"/api/v1/requirements/{spec['requirements'][1]['id']}/stories/regenerate", headers=user.headers)
    assert r.status_code == 200
    assert client.delete(f"/api/v1/requirements/{fr['id']}", headers=user.headers).status_code == 204
    after = client.get(f"/api/v1/projects/{pid}/spec", headers=user.headers).json()
    assert fr["id"] not in {r["id"] for r in after["requirements"]}


def test_exports(client: TestClient, user: User) -> None:
    pid = _project_with_source(client, user)
    _analyze(client, user, pid)
    spec = client.get(f"/api/v1/projects/{pid}/spec", headers=user.headers).json()
    rejected = spec["requirements"][0]
    client.patch(f"/api/v1/requirements/{rejected['id']}", json={"review_status": "rejected"}, headers=user.headers)

    md = client.get(f"/api/v1/projects/{pid}/export?format=md", headers=user.headers)
    assert md.status_code == 200 and "attachment" in md.headers["content-disposition"]
    text = md.text
    for section in (
        "## 1. Introduction",
        "## 3. Functional requirements",
        "## 6. User stories",
        "## 8. Open questions",
        "## 9. Glossary",
    ):
        assert section in text
    assert rejected["statement"] not in text  # rejected excluded by default
    assert (
        rejected["statement"]
        in client.get(f"/api/v1/projects/{pid}/export?format=md&include_rejected=true", headers=user.headers).text
    )

    c = client.get(f"/api/v1/projects/{pid}/export?format=csv", headers=user.headers)
    rows = list(csv.reader(io.StringIO(c.content.decode("utf-8-sig"))))
    assert rows[0] == ["Summary", "Description", "Issue Type", "Priority", "Labels", "Acceptance Criteria"]
    assert rows[1][2] == "Story" and rows[1][0].startswith("US-") and "Given" in rows[1][5]

    j = client.get(f"/api/v1/projects/{pid}/export?format=json", headers=user.headers)
    assert j.json()["project"]["id"] == pid
    d = client.get(f"/api/v1/projects/{pid}/export?format=docx", headers=user.headers)
    assert d.status_code == 200 and d.content[:2] == b"PK"
    p = client.get(f"/api/v1/projects/{pid}/export?format=pdf", headers=user.headers)
    assert p.status_code in (200, 503)  # 503 only where WeasyPrint's system libraries are missing
    if p.status_code == 200:
        assert p.content.startswith(b"%PDF")
    assert db_query("select count(*) from audit_log where action = 'export' and entity_id = %s", (pid,))[0][0] >= 5


def test_startup_recovery_fails_orphaned_runs(client: TestClient, user: User) -> None:
    import psycopg

    from app.db.runs import fail_orphaned_runs
    from tests.conftest import DB_URL

    done = _project_with_source(client, user)
    run = _analyze(client, user, done)
    fresh = _project_with_source(client, user)
    db_query("update analysis_runs set status = 'running', finished_at = null where id = %s", (run["id"],))
    db_query("update projects set status = 'analyzing' where id in (%s, %s)", (done, fresh))
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        assert fail_orphaned_runs(conn) >= 1
    assert db_query("select status, error_code from analysis_runs where id = %s", (run["id"],)) == [
        ("failed", "INTERNAL")
    ]
    assert db_query("select status::text from projects where id = %s", (done,)) == [("ready",)]
    assert db_query("select status::text from projects where id = %s", (fresh,)) == [("draft",)]
