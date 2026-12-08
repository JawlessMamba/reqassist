"""Spec items repository: requirements, stories + criteria, issues, clarifying questions."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any
from uuid import UUID

from app.db.types import Conn, jsonb
from app.schemas.api import CriterionOut, IssueOut, QuestionOut, RequirementOut, SourceRef, StoryOut

_REQ_COLS = """id, code, type::text as type, nfr_category::text as nfr_category, title, statement, rationale,
  priority::text as priority, priority_reason, review_status::text as review_status, source_refs, inferred,
  confidence, acceptance_criteria, ai_suggestion, user_edited, manual, run_id, created_at, updated_at"""


def _code_key(code: str) -> tuple[int, int]:
    prefix, _, num = code.partition("-")
    order = {"FR": 0, "NFR": 1, "CON": 2, "BR": 3, "US": 4}
    return order.get(prefix, 9), int(num) if num.isdigit() else 0


def _requirement(row: dict[str, Any], titles: dict[str, str]) -> RequirementOut:
    refs = []
    for r in row.pop("source_refs") or []:
        sid = r.get("source_id")
        refs.append(
            SourceRef(
                source_id=sid,
                source_title=titles.get(str(sid)) if sid else None,
                quote=r.get("quote", ""),
                verified=r.get("verified", True),
            )
        )
    crit = [CriterionOut(**c) for c in (row.pop("acceptance_criteria") or [])]
    if row.get("confidence") is not None:
        row["confidence"] = float(row["confidence"])
    return RequirementOut(**row, source_refs=refs, acceptance_criteria=crit)


def source_titles(conn: Conn, org_id: UUID, project_id: UUID) -> dict[str, str]:
    rows = conn.execute("select id, title from sources where org_id = %s and project_id = %s", (org_id, project_id))
    return {str(r["id"]): r["title"] for r in rows.fetchall()}


# ---------------------------------------------------------------- requirements
def list_requirements(conn: Conn, org_id: UUID, project_id: UUID) -> list[RequirementOut]:
    titles = source_titles(conn, org_id, project_id)
    rows = conn.execute(
        f"select {_REQ_COLS} from requirements where org_id = %s and project_id = %s and deleted_at is null",
        (org_id, project_id),
    ).fetchall()
    reqs = [_requirement(dict(r), titles) for r in rows]
    reqs.sort(key=lambda r: _code_key(r.code))
    return reqs


def get_requirement(conn: Conn, org_id: UUID, req_id: UUID) -> tuple[UUID, RequirementOut] | None:
    row = conn.execute(
        f"select project_id, {_REQ_COLS} from requirements where org_id = %s and id = %s and deleted_at is null",
        (org_id, req_id),
    ).fetchone()
    if not row:
        return None
    data = dict(row)
    project_id = data.pop("project_id")
    return project_id, _requirement(data, source_titles(conn, org_id, project_id))


def next_numbers(conn: Conn, project_id: UUID) -> dict[str, int]:
    """Highest number used per prefix (including soft-deleted rows, so codes are never reused)."""
    out: dict[str, int] = defaultdict(int)
    for r in conn.execute("select code from requirements where project_id = %s", (project_id,)).fetchall():
        m = re.match(r"^(FR|NFR|CON|BR)-(\d+)$", r["code"])
        if m:
            out[m.group(1)] = max(out[m.group(1)], int(m.group(2)))
    for r in conn.execute("select code from user_stories where project_id = %s", (project_id,)).fetchall():
        m = re.match(r"^US-(\d+)$", r["code"])
        if m:
            out["US"] = max(out["US"], int(m.group(1)))
    return dict(out)


def kept_numbers(conn: Conn, project_id: UUID) -> dict[str, int]:
    """Highest code numbers among items that survive an initial re-analysis (user-edited or manual)."""
    out: dict[str, int] = defaultdict(int)
    rows = conn.execute(
        "select id, code from requirements where project_id = %s and (user_edited or manual)", (project_id,)
    ).fetchall()
    for r in rows:
        m = re.match(r"^(FR|NFR|CON|BR)-(\d+)$", r["code"])
        if m:
            out[m.group(1)] = max(out[m.group(1)], int(m.group(2)))
    if rows:
        for s in conn.execute(
            "select code from user_stories where requirement_id = any(%s)", ([r["id"] for r in rows],)
        ).fetchall():
            m = re.match(r"^US-(\d+)$", s["code"])
            if m:
                out["US"] = max(out["US"], int(m.group(1)))
    return dict(out)


def insert_requirement(conn: Conn, org_id: UUID, project_id: UUID, run_id: UUID | None, **f: Any) -> UUID:
    row = conn.execute(
        """insert into requirements (org_id, project_id, run_id, code, type, nfr_category, title, statement,
             rationale, priority, priority_reason, source_refs, inferred, confidence, acceptance_criteria,
             user_edited, manual)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
        (
            org_id,
            project_id,
            run_id,
            f["code"],
            f["type"],
            f.get("nfr_category"),
            f["title"],
            f["statement"],
            f.get("rationale"),
            f.get("priority", "should"),
            f.get("priority_reason"),
            jsonb(f.get("source_refs", [])),
            f.get("inferred", False),
            f.get("confidence"),
            jsonb(f.get("acceptance_criteria", [])),
            f.get("user_edited", False),
            f.get("manual", False),
        ),
    ).fetchone()
    assert row
    return row["id"]  # type: ignore[no-any-return]


def update_requirement(conn: Conn, org_id: UUID, req_id: UUID, fields: dict[str, Any]) -> bool:
    json_cols = {"acceptance_criteria", "source_refs"}
    allowed = {
        "type",
        "nfr_category",
        "title",
        "statement",
        "rationale",
        "priority",
        "review_status",
        "acceptance_criteria",
        "source_refs",
        "user_edited",
        "ai_suggestion",
        "run_id",
        "inferred",
        "priority_reason",
        "confidence",
        "code",
    }
    cols = [c for c in fields if c in allowed]
    if not cols:
        return True
    sets = ", ".join(f"{c} = %s" for c in cols)
    values = [jsonb(fields[c]) if c in json_cols else fields[c] for c in cols]
    res = conn.execute(
        f"update requirements set {sets} where org_id = %s and id = %s and deleted_at is null",
        [*values, org_id, req_id],
    )
    return res.rowcount > 0


def soft_delete_requirement(conn: Conn, org_id: UUID, req_id: UUID) -> bool:
    res = conn.execute(
        "update requirements set deleted_at = now() where org_id = %s and id = %s and deleted_at is null",
        (org_id, req_id),
    )
    if res.rowcount:
        conn.execute("delete from user_stories where org_id = %s and requirement_id = %s", (org_id, req_id))
    return res.rowcount > 0


def delete_ai_requirements(conn: Conn, org_id: UUID, project_id: UUID) -> None:
    """Initial re-analysis: drop AI items the user never touched (their stories cascade)."""
    conn.execute(
        """delete from requirements where org_id = %s and project_id = %s
           and not user_edited and not manual""",
        (org_id, project_id),
    )


# ---------------------------------------------------------------- stories
def _stories(conn: Conn, org_id: UUID, where: str, params: list[Any]) -> list[StoryOut]:
    rows = conn.execute(
        f"""select s.id, s.requirement_id, r.code as requirement_code, s.code, s.role, s.goal, s.benefit,
                   s.priority::text as priority, s.review_status::text as review_status, s.invest_notes,
                   s.ai_suggestion, s.user_edited, s.run_id, s.created_at, s.updated_at
            from user_stories s left join requirements r on r.id = s.requirement_id
            where s.org_id = %s and {where}""",
        [org_id, *params],
    ).fetchall()
    ids = [r["id"] for r in rows]
    crit: dict[UUID, list[CriterionOut]] = defaultdict(list)
    if ids:
        for c in conn.execute(
            """select story_id, given, "when", "then" from acceptance_criteria
               where org_id = %s and story_id = any(%s) order by story_id, position""",
            (org_id, ids),
        ).fetchall():
            crit[c["story_id"]].append(CriterionOut(given=c["given"], when=c["when"], then=c["then"]))
    stories = [StoryOut(**dict(r), acceptance_criteria=crit[r["id"]]) for r in rows]
    stories.sort(key=lambda s: _code_key(s.code))
    return stories


def list_stories(conn: Conn, org_id: UUID, project_id: UUID) -> list[StoryOut]:
    return _stories(conn, org_id, "s.project_id = %s", [project_id])


def get_story(conn: Conn, org_id: UUID, story_id: UUID) -> tuple[UUID, StoryOut] | None:
    row = conn.execute("select project_id from user_stories where org_id = %s and id = %s", (org_id, story_id))
    found = row.fetchone()
    if not found:
        return None
    stories = _stories(conn, org_id, "s.id = %s", [story_id])
    return found["project_id"], stories[0]


def insert_story(
    conn: Conn,
    org_id: UUID,
    project_id: UUID,
    run_id: UUID | None,
    requirement_id: UUID | None,
    code: str,
    *,
    role: str,
    goal: str,
    benefit: str,
    priority: str,
    criteria: list[dict[str, str]],
    user_edited: bool = False,
) -> UUID:
    row = conn.execute(
        """insert into user_stories (org_id, project_id, requirement_id, run_id, code, role, goal, benefit, priority,
             user_edited)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
        (org_id, project_id, requirement_id, run_id, code, role, goal, benefit, priority, user_edited),
    ).fetchone()
    assert row
    replace_criteria(conn, org_id, row["id"], criteria)
    return row["id"]  # type: ignore[no-any-return]


def replace_criteria(conn: Conn, org_id: UUID, story_id: UUID, criteria: list[dict[str, str]]) -> None:
    conn.execute("delete from acceptance_criteria where org_id = %s and story_id = %s", (org_id, story_id))
    for pos, c in enumerate(criteria):
        conn.execute(
            """insert into acceptance_criteria (org_id, story_id, position, given, "when", "then")
               values (%s, %s, %s, %s, %s, %s)""",
            (org_id, story_id, pos, c["given"], c["when"], c["then"]),
        )


def update_story(conn: Conn, org_id: UUID, story_id: UUID, fields: dict[str, Any]) -> bool:
    allowed = {"role", "goal", "benefit", "priority", "review_status", "user_edited", "ai_suggestion", "run_id"}
    cols = [c for c in fields if c in allowed]
    if not cols:
        return True
    sets = ", ".join(f"{c} = %s" for c in cols)
    res = conn.execute(
        f"update user_stories set {sets} where org_id = %s and id = %s",
        [*(fields[c] for c in cols), org_id, story_id],
    )
    return res.rowcount > 0


def delete_story(conn: Conn, org_id: UUID, story_id: UUID) -> bool:
    return conn.execute("delete from user_stories where org_id = %s and id = %s", (org_id, story_id)).rowcount > 0


def delete_ai_stories_for(conn: Conn, org_id: UUID, requirement_id: UUID) -> None:
    conn.execute(
        "delete from user_stories where org_id = %s and requirement_id = %s and not user_edited",
        (org_id, requirement_id),
    )


# ---------------------------------------------------------------- issues + questions
_ISSUE_COLS = """id, kind::text as kind, severity::text as severity, quote, explanation, suggestion, requirement_id,
  requirement_codes, status::text as status, run_id, created_at"""
_Q_COLS = """id, issue_id, question, why, priority::text as priority, answer, answered_at, status::text as status,
  run_id, created_at"""


def list_issues(conn: Conn, org_id: UUID, project_id: UUID) -> list[IssueOut]:
    rows = conn.execute(
        f"""select {_ISSUE_COLS} from issues where org_id = %s and project_id = %s
            order by case severity when 'high' then 0 when 'medium' then 1 else 2 end, created_at""",
        (org_id, project_id),
    ).fetchall()
    return [IssueOut(**r) for r in rows]


def get_issue(conn: Conn, org_id: UUID, issue_id: UUID) -> tuple[UUID, IssueOut] | None:
    row = conn.execute(
        f"select project_id, {_ISSUE_COLS} from issues where org_id = %s and id = %s",
        (org_id, issue_id),
    ).fetchone()
    if not row:
        return None
    data = dict(row)
    pid = data.pop("project_id")
    return pid, IssueOut(**data)


def insert_issue(conn: Conn, org_id: UUID, project_id: UUID, run_id: UUID | None, **f: Any) -> UUID:
    row = conn.execute(
        """insert into issues (org_id, project_id, run_id, kind, severity, quote, explanation, suggestion,
             requirement_id, requirement_codes)
           values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) returning id""",
        (
            org_id,
            project_id,
            run_id,
            f["kind"],
            f["severity"],
            f.get("quote"),
            f["explanation"],
            f.get("suggestion"),
            f.get("requirement_id"),
            jsonb(f.get("requirement_codes", [])),
        ),
    ).fetchone()
    assert row
    return row["id"]  # type: ignore[no-any-return]


def update_issue_status(conn: Conn, org_id: UUID, issue_id: UUID, status: str) -> bool:
    res = conn.execute("update issues set status = %s where org_id = %s and id = %s", (status, org_id, issue_id))
    return res.rowcount > 0


def delete_issues(conn: Conn, org_id: UUID, project_id: UUID, statuses: tuple[str, ...]) -> None:
    conn.execute(
        "delete from issues where org_id = %s and project_id = %s and status = any(%s)",
        (org_id, project_id, list(statuses)),
    )


def list_questions(conn: Conn, org_id: UUID, project_id: UUID) -> list[QuestionOut]:
    rows = conn.execute(
        f"""select {_Q_COLS} from clarifying_questions where org_id = %s and project_id = %s
            order by case status when 'open' then 0 when 'answered' then 1 else 2 end,
                     case priority when 'high' then 0 when 'medium' then 1 else 2 end, created_at""",
        (org_id, project_id),
    ).fetchall()
    return [QuestionOut(**r) for r in rows]


def get_question(conn: Conn, org_id: UUID, q_id: UUID) -> tuple[UUID, QuestionOut] | None:
    row = conn.execute(
        f"select project_id, {_Q_COLS} from clarifying_questions where org_id = %s and id = %s",
        (org_id, q_id),
    ).fetchone()
    if not row:
        return None
    data = dict(row)
    pid = data.pop("project_id")
    return pid, QuestionOut(**data)


def insert_question(conn: Conn, org_id: UUID, project_id: UUID, run_id: UUID | None, **f: Any) -> UUID:
    row = conn.execute(
        """insert into clarifying_questions (org_id, project_id, run_id, issue_id, question, why, priority)
           values (%s,%s,%s,%s,%s,%s,%s) returning id""",
        (org_id, project_id, run_id, f.get("issue_id"), f["question"], f.get("why"), f["priority"]),
    ).fetchone()
    assert row
    return row["id"]  # type: ignore[no-any-return]


def update_question(conn: Conn, org_id: UUID, q_id: UUID, fields: dict[str, Any]) -> bool:
    cols = [c for c in fields if c in {"answer", "status", "answered_at"}]
    if not cols:
        return True
    sets = ", ".join(f"{c} = %s" for c in cols)
    res = conn.execute(
        f"update clarifying_questions set {sets} where org_id = %s and id = %s",
        [*(fields[c] for c in cols), org_id, q_id],
    )
    return res.rowcount > 0


def delete_unanswered_questions(conn: Conn, org_id: UUID, project_id: UUID) -> None:
    conn.execute(
        "delete from clarifying_questions where org_id = %s and project_id = %s and status <> 'answered'",
        (org_id, project_id),
    )
