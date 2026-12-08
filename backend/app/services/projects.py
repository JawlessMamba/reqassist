"""Projects and account business logic."""

from __future__ import annotations

import logging
from uuid import UUID

from app.core.config import get_settings
from app.core.deps import CurrentMember
from app.core.errors import AppError, not_found
from app.db import accounts, projects
from app.db.pool import transaction
from app.db.storage import delete_auth_user, get_storage
from app.schemas.api import MeOut, OrgOut, ProjectCreate, ProjectOut, ProjectUpdate, UsageOut, UserOut
from app.services.analysis import resets_at, utc_day

log = logging.getLogger("reqassist.projects")


def me(member: CurrentMember) -> MeOut:
    day = utc_day()
    with transaction() as conn:
        today = accounts.usage_today(conn, member.org_id, member.user_id, day)
        month = accounts.usage_month(conn, member.org_id, member.user_id, day)
    return MeOut(
        user=UserOut(id=member.user_id, email=member.email, full_name=member.full_name),
        org=OrgOut(id=member.org_id, name=member.org_name, role=member.role),
        usage=UsageOut(
            day=day.isoformat(),
            analyses=int(today["analyses"]),
            analyses_limit=get_settings().daily_analysis_limit,
            llm_calls=int(today["llm_calls"]),
            tokens_in=int(today["tokens_in"]),
            tokens_out=int(today["tokens_out"]),
            resets_at=resets_at(),
            month_analyses=month["analyses"],
            month_tokens=month["tokens"],
        ),
    )


def list_projects(member: CurrentMember, status: str | None, q: str | None) -> list[ProjectOut]:
    with transaction() as conn:
        return projects.list_projects(conn, member.org_id, status, q)


def require_project(member: CurrentMember, project_id: UUID) -> ProjectOut:
    with transaction() as conn:
        p = projects.get_project(conn, member.org_id, project_id)
    if p is None:
        raise not_found("Project")
    return p


def create_project(member: CurrentMember, body: ProjectCreate) -> ProjectOut:
    with transaction() as conn:
        pid = projects.create_project(
            conn,
            member.org_id,
            member.user_id,
            body.name,
            body.client_name or None,
            body.description or None,
            body.confidential,
        )
        accounts.audit(
            conn, org_id=member.org_id, user_id=member.user_id, action="project.create", entity="project", entity_id=pid
        )
        p = projects.get_project(conn, member.org_id, pid)
    assert p
    return p


def update_project(member: CurrentMember, project_id: UUID, body: ProjectUpdate) -> ProjectOut:
    fields = body.model_dump(exclude_unset=True)
    if "status" in fields and fields["status"] == "analyzing":
        raise AppError("VALIDATION_ERROR", "Status 'analyzing' is set by the system.", 422)
    with transaction() as conn:
        current = projects.get_project(conn, member.org_id, project_id, for_update=True)
        if current is None:
            raise not_found("Project")
        if "status" in fields and current.status == "analyzing":
            raise AppError("CONFLICT", "Wait for the running analysis to finish.", 409)
        if fields.get("status") == "draft" and current.current_run_id is not None:
            fields["status"] = "ready"  # un-archiving a project that has a spec
        projects.update_project(conn, member.org_id, project_id, fields)
        if "status" in fields:
            accounts.audit(
                conn,
                org_id=member.org_id,
                user_id=member.user_id,
                action=f"project.{fields['status']}",
                entity="project",
                entity_id=project_id,
            )
        p = projects.get_project(conn, member.org_id, project_id)
    assert p
    return p


def delete_project(member: CurrentMember, project_id: UUID) -> None:
    if member.role not in ("owner", "admin"):
        raise not_found("Project")  # members cannot delete; do not reveal existence (spec §6.2)
    with transaction() as conn:
        if projects.get_project(conn, member.org_id, project_id, for_update=True) is None:
            raise not_found("Project")
        paths = projects.delete_project(conn, member.org_id, project_id)
        accounts.audit(
            conn,
            org_id=member.org_id,
            user_id=member.user_id,
            action="project.delete",
            entity="project",
            entity_id=project_id,
        )
    try:
        get_storage().delete(paths)
    except Exception:
        log.exception("storage_cleanup_failed", extra={"project_id": str(project_id), "files": len(paths)})


def delete_account(member: CurrentMember) -> None:
    """Removes the org (all projects, sources, runs...), its files, and the Supabase Auth user."""
    if member.role != "owner":
        raise AppError("VALIDATION_ERROR", "Only the workspace owner can delete it.", 422)
    with transaction() as conn:
        paths = accounts.delete_org_data(conn, member.org_id)
        accounts.audit(
            conn, org_id=None, user_id=member.user_id, action="account.delete", metadata={"org_id": str(member.org_id)}
        )
    try:
        get_storage().delete(paths)
    except Exception:
        log.exception("storage_cleanup_failed", extra={"files": len(paths)})
    try:
        delete_auth_user(str(member.user_id))
    except Exception:
        # Org data is already gone; a leftover login owns nothing and gets a fresh empty workspace.
        log.exception("auth_user_delete_failed")
