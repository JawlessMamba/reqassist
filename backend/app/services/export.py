"""Export orchestration (US-17, US-18)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from app.core.deps import CurrentMember
from app.db import accounts, projects
from app.db.pool import transaction
from app.export import builder, formats
from app.services.spec import get_spec


@dataclass(frozen=True)
class ExportFile:
    content: bytes
    media_type: str
    filename: str


def _slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-")[:60] or "project"


def export(member: CurrentMember, project_id: UUID, fmt: str, include_rejected: bool) -> ExportFile:
    spec = get_spec(member, project_id)
    with transaction() as conn:
        sources = projects.list_sources(conn, member.org_id, project_id)
    doc = builder.build(spec, sources, include_rejected)
    base = f"{_slug(spec.project.name)}-SRS-{doc.version}"
    if fmt == "md":
        out = ExportFile(formats.to_markdown(doc).encode("utf-8"), "text/markdown; charset=utf-8", f"{base}.md")
    elif fmt == "csv":
        out = ExportFile(
            formats.to_jira_csv(doc).encode("utf-8"),
            "text/csv; charset=utf-8",
            f"{_slug(spec.project.name)}-jira-stories.csv",
        )
    elif fmt == "json":
        out = ExportFile(formats.to_json(spec, include_rejected).encode("utf-8"), "application/json", f"{base}.json")
    elif fmt == "docx":
        out = ExportFile(
            formats.to_docx(doc),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            f"{base}.docx",
        )
    else:
        out = ExportFile(formats.to_pdf(doc), "application/pdf", f"{base}.pdf")
    with transaction() as conn:
        accounts.audit(
            conn,
            org_id=member.org_id,
            user_id=member.user_id,
            action="export",
            entity="project",
            entity_id=project_id,
            metadata={"format": fmt, "include_rejected": include_rejected},
        )
    return out
