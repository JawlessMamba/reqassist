"""Routers for individual sources, requirements, stories, issues and questions."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Response

from app.core.deps import Member
from app.schemas.api import (
    IssueOut,
    IssueUpdate,
    QuestionOut,
    QuestionUpdate,
    RequirementOut,
    RequirementUpdate,
    SourceOut,
    SourceUpdate,
    SpecOut,
    StoryCreate,
    StoryOut,
    StoryUpdate,
)
from app.services import analysis, sources
from app.services import spec as spec_service

router = APIRouter()


@router.patch("/sources/{source_id}", response_model=SourceOut, tags=["sources"])
def update_source(member: Member, source_id: UUID, body: SourceUpdate) -> SourceOut:
    return sources.update_source(member, source_id, body)


@router.post("/sources/{source_id}/retry", response_model=SourceOut, tags=["sources"])
def retry_source(member: Member, source_id: UUID, background: BackgroundTasks) -> SourceOut:
    src, ext = sources.retry_source(member, source_id)
    background.add_task(sources.process_upload, member, source_id, ext)
    return src


@router.delete("/sources/{source_id}", status_code=204, tags=["sources"])
def delete_source(member: Member, source_id: UUID) -> Response:
    sources.delete_source(member, source_id)
    return Response(status_code=204)


@router.patch("/requirements/{req_id}", response_model=RequirementOut, tags=["spec"])
def update_requirement(member: Member, req_id: UUID, body: RequirementUpdate) -> RequirementOut:
    return spec_service.update_requirement(member, req_id, body)


@router.delete("/requirements/{req_id}", status_code=204, tags=["spec"])
def delete_requirement(member: Member, req_id: UUID) -> Response:
    spec_service.delete_requirement(member, req_id)
    return Response(status_code=204)


@router.post("/requirements/{req_id}/stories", response_model=StoryOut, status_code=201, tags=["spec"])
def create_story(member: Member, req_id: UUID, body: StoryCreate) -> StoryOut:
    return spec_service.create_story(member, req_id, body)


@router.post("/requirements/{req_id}/stories/regenerate", response_model=SpecOut, tags=["spec"])
def regenerate_stories(member: Member, req_id: UUID) -> SpecOut:
    project_id = analysis.regenerate_stories(member, req_id)
    return spec_service.get_spec(member, project_id)


@router.patch("/stories/{story_id}", response_model=StoryOut, tags=["spec"])
def update_story(member: Member, story_id: UUID, body: StoryUpdate) -> StoryOut:
    return spec_service.update_story(member, story_id, body)


@router.delete("/stories/{story_id}", status_code=204, tags=["spec"])
def delete_story(member: Member, story_id: UUID) -> Response:
    spec_service.delete_story(member, story_id)
    return Response(status_code=204)


@router.patch("/issues/{issue_id}", response_model=IssueOut, tags=["spec"])
def update_issue(member: Member, issue_id: UUID, body: IssueUpdate) -> IssueOut:
    return spec_service.update_issue(member, issue_id, body)


@router.patch("/questions/{question_id}", response_model=QuestionOut, tags=["spec"])
def update_question(member: Member, question_id: UUID, body: QuestionUpdate) -> QuestionOut:
    return spec_service.update_question(member, question_id, body)
