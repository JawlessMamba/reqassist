"""Routers: HTTP only. They call services; never the database or LLM directly (spec §8.3)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, File, Query, Response, UploadFile, status

from app.core.config import get_settings
from app.core.deps import Member
from app.core.errors import AppError, not_found
from app.db import runs as runs_repo
from app.db.pool import transaction
from app.schemas.api import (
    AnalyzeAccepted,
    AnalyzeIn,
    ExportQuery,
    MeOut,
    Overview,
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    RequirementCreate,
    RequirementOut,
    RunOut,
    SourceOut,
    SourceTextCreate,
    SpecOut,
)
from app.schemas.common import ExportFormat, ProjectStatus
from app.services import analysis, projects, sources
from app.services import export as export_service
from app.services import spec as spec_service

router = APIRouter()


# ---------------------------------------------------------------- account
@router.get("/me", response_model=MeOut, tags=["account"])
def get_me(member: Member) -> MeOut:
    return projects.me(member)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT, tags=["account"])
def delete_me(member: Member) -> Response:
    projects.delete_account(member)
    return Response(status_code=204)


# ---------------------------------------------------------------- projects
@router.get("/projects", response_model=list[ProjectOut], tags=["projects"])
def list_projects(
    member: Member,
    status_filter: Annotated[ProjectStatus | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> list[ProjectOut]:
    return projects.list_projects(member, status_filter, q)


@router.post("/projects", response_model=ProjectOut, status_code=201, tags=["projects"])
def create_project(member: Member, body: ProjectCreate) -> ProjectOut:
    return projects.create_project(member, body)


@router.get("/projects/{project_id}", response_model=ProjectOut, tags=["projects"])
def get_project(member: Member, project_id: UUID) -> ProjectOut:
    return projects.require_project(member, project_id)


@router.patch("/projects/{project_id}", response_model=ProjectOut, tags=["projects"])
def update_project(member: Member, project_id: UUID, body: ProjectUpdate) -> ProjectOut:
    return projects.update_project(member, project_id, body)


@router.delete("/projects/{project_id}", status_code=204, tags=["projects"])
def delete_project(member: Member, project_id: UUID) -> Response:
    projects.delete_project(member, project_id)
    return Response(status_code=204)


# ---------------------------------------------------------------- sources
@router.get("/projects/{project_id}/sources", response_model=list[SourceOut], tags=["sources"])
def list_sources(member: Member, project_id: UUID) -> list[SourceOut]:
    return sources.list_sources(member, project_id)


@router.post("/projects/{project_id}/sources/text", response_model=SourceOut, status_code=201, tags=["sources"])
def add_text_source(member: Member, project_id: UUID, body: SourceTextCreate) -> SourceOut:
    return sources.add_text(member, project_id, body)


@router.post("/projects/{project_id}/sources/upload", response_model=SourceOut, status_code=201, tags=["sources"])
def upload_source(
    member: Member, project_id: UUID, background: BackgroundTasks, file: Annotated[UploadFile, File()]
) -> SourceOut:
    s = get_settings()
    cap = max(s.max_document_bytes, s.max_audio_bytes)
    data = file.file.read(cap + 1)  # never read more than the cap into memory
    if len(data) > cap:
        raise AppError("FILE_TOO_LARGE", f"File is too large. The limit is {cap // (1024 * 1024)} MB.", 413)
    src, ext = sources.accept_upload(member, project_id, file.filename or "upload", data)
    background.add_task(sources.process_upload, member, src.id, ext)
    return src


# ---------------------------------------------------------------- analysis
@router.post("/projects/{project_id}/analyze", response_model=AnalyzeAccepted, status_code=202, tags=["analysis"])
def analyze(member: Member, project_id: UUID, body: AnalyzeIn, background: BackgroundTasks) -> AnalyzeAccepted:
    run_id = analysis.start_analysis(member, project_id, body.mode)
    background.add_task(analysis.run_analysis, run_id, member.org_id, project_id, member.user_id, body.mode)
    return AnalyzeAccepted(run_id=run_id)


@router.get("/projects/{project_id}/runs", response_model=list[RunOut], tags=["analysis"])
def list_runs(member: Member, project_id: UUID) -> list[RunOut]:
    projects.require_project(member, project_id)
    with transaction() as conn:
        return runs_repo.list_runs(conn, member.org_id, project_id)


@router.get("/runs/{run_id}", response_model=RunOut, tags=["analysis"])
def get_run(member: Member, run_id: UUID) -> RunOut:
    with transaction() as conn:
        run = runs_repo.get_run(conn, member.org_id, run_id)
    if run is None:
        raise not_found("Run")
    return run


# ---------------------------------------------------------------- spec
@router.get("/projects/{project_id}/spec", response_model=SpecOut, tags=["spec"])
def get_spec(member: Member, project_id: UUID) -> SpecOut:
    return spec_service.get_spec(member, project_id)


@router.put("/projects/{project_id}/overview", response_model=Overview, tags=["spec"])
def put_overview(member: Member, project_id: UUID, body: Overview) -> Overview:
    return spec_service.update_overview(member, project_id, body)


@router.post("/projects/{project_id}/requirements", response_model=RequirementOut, status_code=201, tags=["spec"])
def create_requirement(member: Member, project_id: UUID, body: RequirementCreate) -> RequirementOut:
    return spec_service.create_requirement(member, project_id, body)


@router.get("/projects/{project_id}/export", tags=["export"], response_class=Response)
def export(
    member: Member,
    project_id: UUID,
    format: Annotated[ExportFormat, Query()],
    include_rejected: Annotated[bool, Query()] = False,
) -> Response:
    q = ExportQuery(format=format, include_rejected=include_rejected)
    f = export_service.export(member, project_id, q.format, q.include_rejected)
    return Response(
        content=f.content,
        media_type=f.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{f.filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
