"""Spec package reads and manual edits (US-10, US-13, US-15)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.core.deps import CurrentMember
from app.core.errors import not_found, validation
from app.db import projects, runs, spec
from app.db.pool import transaction
from app.db.types import jsonb
from app.schemas.api import (
    IssueOut,
    IssueUpdate,
    Overview,
    QuestionOut,
    QuestionUpdate,
    RequirementCreate,
    RequirementOut,
    RequirementUpdate,
    SpecOut,
    StoryCreate,
    StoryOut,
    StoryUpdate,
)
from app.schemas.common import CODE_PREFIX

CONTENT_FIELDS = {"type", "nfr_category", "title", "statement", "rationale", "priority", "acceptance_criteria"}


def get_spec(member: CurrentMember, project_id: UUID) -> SpecOut:
    with transaction() as conn:
        project = projects.get_project(conn, member.org_id, project_id)
        if project is None:
            raise not_found("Project")
        ov = projects.get_overview(conn, member.org_id, project_id)
        current = runs.get_run(conn, member.org_id, project.current_run_id) if project.current_run_id else None
        return SpecOut(
            project=project,
            overview=Overview.model_validate(ov) if ov else None,
            requirements=spec.list_requirements(conn, member.org_id, project_id),
            stories=spec.list_stories(conn, member.org_id, project_id),
            issues=spec.list_issues(conn, member.org_id, project_id),
            questions=spec.list_questions(conn, member.org_id, project_id),
            current_run=current,
        )


def update_overview(member: CurrentMember, project_id: UUID, body: Overview) -> Overview:
    data = body.model_dump()
    data["user_edited"] = True  # protects it from being overwritten by a later analysis
    with transaction() as conn:
        if not projects.update_project(conn, member.org_id, project_id, {"overview": jsonb(data)}):
            raise not_found("Project")
    return Overview.model_validate(data)


# ---------------------------------------------------------------- requirements
def create_requirement(member: CurrentMember, project_id: UUID, body: RequirementCreate) -> RequirementOut:
    if body.type != "non_functional" and body.nfr_category:
        body.nfr_category = None
    with transaction() as conn:
        if projects.get_project(conn, member.org_id, project_id, for_update=True) is None:
            raise not_found("Project")
        prefix = CODE_PREFIX[body.type]
        n = spec.next_numbers(conn, project_id).get(prefix, 0) + 1
        rid = spec.insert_requirement(
            conn,
            member.org_id,
            project_id,
            None,
            code=f"{prefix}-{n:03d}",
            type=body.type,
            nfr_category=body.nfr_category,
            title=body.title,
            statement=body.statement,
            rationale=body.rationale,
            priority=body.priority,
            inferred=False,
            user_edited=True,
            manual=True,
        )
        projects.touch_project(conn, member.org_id, project_id)
        found = spec.get_requirement(conn, member.org_id, rid)
    assert found
    return found[1]


def update_requirement(member: CurrentMember, req_id: UUID, body: RequirementUpdate) -> RequirementOut:
    fields: dict[str, Any] = body.model_dump(exclude_unset=True)
    dismiss = fields.pop("dismiss_suggestion", None)
    with transaction() as conn:
        found = spec.get_requirement(conn, member.org_id, req_id)
        if found is None:
            raise not_found("Requirement")
        project_id, current = found
        # Approve/reject alone is a review action, not an edit; only content changes lock the item.
        edited = bool(CONTENT_FIELDS & fields.keys())
        new_type = fields.get("type", current.type)
        if new_type != current.type:
            # Changing type changes the code prefix (FR -> NFR ...).
            prefix = CODE_PREFIX[new_type]
            fields["code"] = f"{prefix}-{spec.next_numbers(conn, project_id).get(prefix, 0) + 1:03d}"
        if new_type != "non_functional":
            if current.nfr_category is not None or "nfr_category" in fields:
                fields["nfr_category"] = None
        elif not fields.get("nfr_category", current.nfr_category):
            raise validation("Choose a quality category for a non-functional requirement.")
        if "acceptance_criteria" in fields and fields["acceptance_criteria"] is not None:
            fields["acceptance_criteria"] = [dict(c) for c in fields["acceptance_criteria"]]
        if edited:
            fields["user_edited"] = True
        if dismiss:
            fields["ai_suggestion"] = None
        spec.update_requirement(conn, member.org_id, req_id, fields)
        projects.touch_project(conn, member.org_id, project_id)
        out = spec.get_requirement(conn, member.org_id, req_id)
    assert out
    return out[1]


def delete_requirement(member: CurrentMember, req_id: UUID) -> None:
    with transaction() as conn:
        found = spec.get_requirement(conn, member.org_id, req_id)
        if found is None or not spec.soft_delete_requirement(conn, member.org_id, req_id):
            raise not_found("Requirement")
        projects.touch_project(conn, member.org_id, found[0])


# ---------------------------------------------------------------- stories
def create_story(member: CurrentMember, req_id: UUID, body: StoryCreate) -> StoryOut:
    with transaction() as conn:
        found = spec.get_requirement(conn, member.org_id, req_id)
        if found is None:
            raise not_found("Requirement")
        project_id, _ = found
        n = spec.next_numbers(conn, project_id).get("US", 0) + 1
        sid = spec.insert_story(
            conn,
            member.org_id,
            project_id,
            None,
            req_id,
            f"US-{n:03d}",
            role=body.role,
            goal=body.goal,
            benefit=body.benefit,
            priority=body.priority,
            criteria=[c.model_dump() for c in body.acceptance_criteria],
            user_edited=True,
        )
        projects.touch_project(conn, member.org_id, project_id)
        out = spec.get_story(conn, member.org_id, sid)
    assert out
    return out[1]


def update_story(member: CurrentMember, story_id: UUID, body: StoryUpdate) -> StoryOut:
    fields: dict[str, Any] = body.model_dump(exclude_unset=True)
    criteria = fields.pop("acceptance_criteria", None)
    with transaction() as conn:
        found = spec.get_story(conn, member.org_id, story_id)
        if found is None:
            raise not_found("Story")
        if criteria is not None:
            spec.replace_criteria(conn, member.org_id, story_id, [dict(c) for c in criteria])
        if criteria is not None or {"role", "goal", "benefit", "priority"} & fields.keys():
            fields["user_edited"] = True
        spec.update_story(conn, member.org_id, story_id, fields)
        projects.touch_project(conn, member.org_id, found[0])
        out = spec.get_story(conn, member.org_id, story_id)
    assert out
    return out[1]


def delete_story(member: CurrentMember, story_id: UUID) -> None:
    with transaction() as conn:
        found = spec.get_story(conn, member.org_id, story_id)
        if found is None:
            raise not_found("Story")
        spec.delete_story(conn, member.org_id, story_id)
        projects.touch_project(conn, member.org_id, found[0])


# ---------------------------------------------------------------- issues + questions
def update_issue(member: CurrentMember, issue_id: UUID, body: IssueUpdate) -> IssueOut:
    with transaction() as conn:
        if not spec.update_issue_status(conn, member.org_id, issue_id, body.status):
            raise not_found("Issue")
        found = spec.get_issue(conn, member.org_id, issue_id)
    assert found
    return found[1]


def update_question(member: CurrentMember, q_id: UUID, body: QuestionUpdate) -> QuestionOut:
    fields: dict[str, Any] = body.model_dump(exclude_unset=True)
    if "answer" in fields:
        answer = (fields["answer"] or "").strip()
        fields["answer"] = answer or None
        fields["answered_at"] = datetime.now(UTC) if answer else None
        fields.setdefault("status", "answered" if answer else "open")
    with transaction() as conn:
        if not spec.update_question(conn, member.org_id, q_id, fields):
            raise not_found("Question")
        found = spec.get_question(conn, member.org_id, q_id)
    assert found
    return found[1]
