"""Schemas every LLM response must validate against (spec §5.4). Invalid output never reaches the DB."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import IssueKind, NfrCategory, Priority, RequirementType, Severity


class _Lenient(BaseModel):
    # LLMs sometimes add extra keys; ignore them rather than failing the whole stage.
    model_config = ConfigDict(extra="ignore")


# ---- detect language
class LanguageResult(_Lenient):
    language: Literal["english", "urdu", "roman_urdu", "mixed"]


# ---- extract.v1
class Candidate(_Lenient):
    statement: str = Field(min_length=5, max_length=1000)
    quote: str = Field(default="", max_length=2000)
    source_index: int = Field(default=1, ge=1)
    inferred: bool = False


class ExtractResult(_Lenient):
    candidates: list[Candidate] = Field(default_factory=list)


# ---- merge.v1
class MergedRequirement(_Lenient):
    statement: str = Field(min_length=5, max_length=1000)
    quotes: list[str] = Field(default_factory=list)
    source_indexes: list[int] = Field(default_factory=list)
    inferred: bool = False


class MergeResult(_Lenient):
    requirements: list[MergedRequirement] = Field(default_factory=list)


# ---- classify.v1
class ClassifiedRequirement(_Lenient):
    index: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=120)
    type: RequirementType
    nfr_category: NfrCategory | None = None
    priority: Priority
    priority_reason: str = Field(default="", max_length=400)
    confidence: float = Field(ge=0, le=1)

    @field_validator("nfr_category", mode="before")
    @classmethod
    def _blank_to_none(cls, v: object) -> object:
        return None if v in ("", "none", "null", "n/a") else v


class ClassifyResult(_Lenient):
    items: list[ClassifiedRequirement]


# ---- ambiguity.v1 (small model confirms lexicon hits)
class AmbiguityFinding(_Lenient):
    hit_index: int = Field(ge=0)
    is_ambiguous: bool
    severity: Severity = "medium"
    explanation: str = Field(default="", max_length=600)
    suggestion: str = Field(default="", max_length=600)


class AmbiguityResult(_Lenient):
    findings: list[AmbiguityFinding] = Field(default_factory=list)


# ---- gaps.v1 (missing info + conflicts) and shared Issue shape
class Issue(_Lenient):
    kind: IssueKind
    severity: Severity
    quote: str | None = None
    explanation: str = Field(min_length=3, max_length=1000)
    suggestion: str = Field(default="", max_length=1000)
    requirement_codes: list[str] = Field(default_factory=list)


class GapsResult(_Lenient):
    issues: list[Issue] = Field(default_factory=list)


# ---- stories.v1
class Criterion(_Lenient):
    given: str = Field(min_length=1, max_length=600)
    when: str = Field(min_length=1, max_length=600)
    then: str = Field(min_length=1, max_length=600)


class Story(_Lenient):
    requirement_code: str
    role: str = Field(min_length=1, max_length=200)
    goal: str = Field(min_length=1, max_length=600)
    benefit: str = Field(min_length=1, max_length=600)
    priority: Priority
    acceptance_criteria: list[Criterion] = Field(min_length=2, max_length=5)


class NfrCriteria(_Lenient):
    requirement_code: str
    acceptance_criteria: list[Criterion] = Field(min_length=1, max_length=5)


class StoriesResult(_Lenient):
    stories: list[Story] = Field(default_factory=list)
    nfr_criteria: list[NfrCriteria] = Field(default_factory=list)


# ---- overview.v1
class UserRole(_Lenient):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=400)


class GlossaryTerm(_Lenient):
    term: str = Field(min_length=1, max_length=120)
    definition: str = Field(min_length=1, max_length=600)


class Question(_Lenient):
    question: str = Field(min_length=5, max_length=600)
    why: str = Field(default="", max_length=400)
    priority: Literal["high", "medium", "low"]
    related_issue_index: int | None = None


class OverviewResult(_Lenient):
    summary: str = Field(min_length=10, max_length=2000)
    goals: list[str] = Field(default_factory=list)
    stakeholders: list[str] = Field(default_factory=list)
    user_roles: list[UserRole] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    out_of_scope: list[str] = Field(default_factory=list)
    glossary: list[GlossaryTerm] = Field(default_factory=list)
    questions: list[Question] = Field(default_factory=list)


# ---- refine.v1
class RefineRequirement(_Lenient):
    title: str = Field(min_length=1, max_length=120)
    statement: str = Field(min_length=5, max_length=1000)
    type: RequirementType
    nfr_category: NfrCategory | None = None
    priority: Priority
    quote: str = ""
    inferred: bool = False

    @field_validator("nfr_category", mode="before")
    @classmethod
    def _blank_to_none(cls, v: object) -> object:
        return None if v in ("", "none", "null", "n/a") else v


class RefineOperation(_Lenient):
    op: Literal["add", "update", "resolve_issue", "no_change"]
    target_code: str | None = None  # for update
    issue_index: int | None = None  # for resolve_issue
    requirement: RefineRequirement | None = None  # for add / update
    reason: str = Field(default="", max_length=600)


class RefineResult(_Lenient):
    operations: list[RefineOperation] = Field(default_factory=list)
