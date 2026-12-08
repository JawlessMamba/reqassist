"""Request/response models for the HTTP API (spec §5.2). The frontend generates TS types from these."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import (
    ExportFormat,
    IssueKind,
    IssueStatus,
    Language,
    NfrCategory,
    Priority,
    ProjectStatus,
    QuestionStatus,
    RequirementType,
    ReviewStatus,
    RunMode,
    RunStatus,
    Severity,
    SourceKind,
    SourceStatus,
)


class Out(BaseModel):
    # Response fields with defaults are always present in the JSON: mark them required in the schema so the
    # generated TypeScript types are not needlessly optional.
    model_config = ConfigDict(from_attributes=True, json_schema_serialization_defaults_required=True)


def _strip(v: object) -> object:
    return v.strip() if isinstance(v, str) else v


# ---------------------------------------------------------------- errors / health / me
class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthOut(Out):
    status: str
    version: str


class UserOut(Out):
    id: UUID
    email: str | None
    full_name: str | None


class OrgOut(Out):
    id: UUID
    name: str
    role: str


class UsageOut(Out):
    day: str
    analyses: int
    analyses_limit: int
    llm_calls: int
    tokens_in: int
    tokens_out: int
    resets_at: datetime
    month_analyses: int
    month_tokens: int


class MeOut(Out):
    user: UserOut
    org: OrgOut
    usage: UsageOut


# ---------------------------------------------------------------- projects
class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    client_name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    confidential: bool = True

    _s = field_validator("name", "client_name", "description", mode="before")(_strip)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    client_name: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    confidential: bool | None = None
    status: ProjectStatus | None = None

    _s = field_validator("name", "client_name", "description", mode="before")(_strip)


class ProjectCounts(Out):
    sources: int = 0
    requirements: int = 0
    stories: int = 0
    open_issues: int = 0
    open_questions: int = 0


class ProjectOut(Out):
    id: UUID
    name: str
    client_name: str | None
    description: str | None
    status: ProjectStatus
    confidential: bool
    current_run_id: UUID | None
    created_at: datetime
    updated_at: datetime
    counts: ProjectCounts = Field(default_factory=ProjectCounts)


# ---------------------------------------------------------------- sources
class SourceTextCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1)

    _s = field_validator("title", mode="before")(_strip)


class SourceUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    raw_text: str | None = None
    included: bool | None = None


class SourceOut(Out):
    id: UUID
    project_id: UUID
    kind: SourceKind
    title: str
    mime_type: str | None
    size_bytes: int | None
    char_count: int
    word_count: int
    language: Language | None
    included: bool
    status: SourceStatus
    error: str | None
    raw_text: str | None
    audio_seconds: float | None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------- runs
class AnalyzeIn(BaseModel):
    mode: RunMode = "initial"


class AnalyzeAccepted(BaseModel):
    run_id: UUID


class RunOut(Out):
    id: UUID
    project_id: UUID
    version: int
    mode: RunMode
    status: RunStatus
    stage: str | None
    provider: str | None
    models: list[str]
    prompt_versions: dict[str, str]
    tokens_in: int
    tokens_out: int
    llm_calls: int
    latency_ms: int | None
    stage_timings: dict[str, int]
    counts: dict[str, int]
    error: str | None
    error_code: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime


# ---------------------------------------------------------------- spec items
class SourceRef(Out):
    source_id: UUID | None = None
    source_title: str | None = None
    quote: str
    verified: bool = True


class CriterionIn(BaseModel):
    given: str = Field(min_length=1, max_length=600)
    when: str = Field(min_length=1, max_length=600)
    then: str = Field(min_length=1, max_length=600)


class CriterionOut(Out):
    given: str
    when: str
    then: str


class RequirementOut(Out):
    id: UUID
    code: str
    type: RequirementType
    nfr_category: NfrCategory | None
    title: str
    statement: str
    rationale: str | None
    priority: Priority
    priority_reason: str | None
    review_status: ReviewStatus
    source_refs: list[SourceRef]
    inferred: bool
    confidence: float | None
    acceptance_criteria: list[CriterionOut]
    ai_suggestion: str | None
    user_edited: bool
    manual: bool
    run_id: UUID | None
    created_at: datetime
    updated_at: datetime


class RequirementCreate(BaseModel):
    type: RequirementType = "functional"
    nfr_category: NfrCategory | None = None
    title: str = Field(min_length=1, max_length=300)
    statement: str = Field(min_length=1, max_length=4000)
    rationale: str | None = Field(default=None, max_length=2000)
    priority: Priority = "should"


class RequirementUpdate(BaseModel):
    type: RequirementType | None = None
    nfr_category: NfrCategory | None = None
    title: str | None = Field(default=None, min_length=1, max_length=300)
    statement: str | None = Field(default=None, min_length=1, max_length=4000)
    rationale: str | None = Field(default=None, max_length=2000)
    priority: Priority | None = None
    review_status: ReviewStatus | None = None
    acceptance_criteria: list[CriterionIn] | None = Field(default=None, max_length=10)
    dismiss_suggestion: bool | None = None


class StoryOut(Out):
    id: UUID
    requirement_id: UUID | None
    requirement_code: str | None
    code: str
    role: str
    goal: str
    benefit: str
    priority: Priority
    review_status: ReviewStatus
    invest_notes: str | None
    ai_suggestion: str | None
    user_edited: bool
    run_id: UUID | None
    acceptance_criteria: list[CriterionOut]
    created_at: datetime
    updated_at: datetime


class StoryCreate(BaseModel):
    role: str = Field(min_length=1, max_length=200)
    goal: str = Field(min_length=1, max_length=600)
    benefit: str = Field(min_length=1, max_length=600)
    priority: Priority = "should"
    acceptance_criteria: list[CriterionIn] = Field(default_factory=list, max_length=10)


class StoryUpdate(BaseModel):
    role: str | None = Field(default=None, min_length=1, max_length=200)
    goal: str | None = Field(default=None, min_length=1, max_length=600)
    benefit: str | None = Field(default=None, min_length=1, max_length=600)
    priority: Priority | None = None
    review_status: ReviewStatus | None = None
    acceptance_criteria: list[CriterionIn] | None = Field(default=None, max_length=10)


class IssueOut(Out):
    id: UUID
    kind: IssueKind
    severity: Severity
    quote: str | None
    explanation: str
    suggestion: str | None
    requirement_id: UUID | None
    requirement_codes: list[str]
    status: IssueStatus
    run_id: UUID | None
    created_at: datetime


class IssueUpdate(BaseModel):
    status: IssueStatus


class QuestionOut(Out):
    id: UUID
    issue_id: UUID | None
    question: str
    why: str | None
    priority: Severity
    answer: str | None
    answered_at: datetime | None
    status: QuestionStatus
    run_id: UUID | None
    created_at: datetime


class QuestionUpdate(BaseModel):
    answer: str | None = Field(default=None, max_length=4000)
    status: QuestionStatus | None = None


class UserRoleOut(Out):
    name: str
    description: str = ""


class GlossaryOut(Out):
    term: str
    definition: str


class Overview(BaseModel):
    model_config = ConfigDict(json_schema_serialization_defaults_required=True)

    summary: str = ""
    goals: list[str] = Field(default_factory=list)
    stakeholders: list[str] = Field(default_factory=list)
    user_roles: list[UserRoleOut] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    glossary: list[GlossaryOut] = Field(default_factory=list)
    user_edited: bool = False


class SpecOut(Out):
    project: ProjectOut
    overview: Overview | None
    requirements: list[RequirementOut]
    stories: list[StoryOut]
    issues: list[IssueOut]
    questions: list[QuestionOut]
    current_run: RunOut | None


class ExportQuery(BaseModel):
    format: ExportFormat
    include_rejected: bool = False
