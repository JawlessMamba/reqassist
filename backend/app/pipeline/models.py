"""Typed intermediate results passed between pipeline stages and to persistence."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.llm.base import Message
from app.llm.router import LLMRouter
from app.llm.usage import RunUsage
from app.schemas.common import IssueKind, NfrCategory, Priority, RequirementType, Severity
from app.schemas.llm import Criterion, OverviewResult


@dataclass
class StageContext:
    router: LLMRouter
    usage: RunUsage
    confidential: bool
    system: Message


@dataclass
class QuoteRef:
    source_id: str | None
    quote: str
    verified: bool


@dataclass
class DraftRequirement:
    statement: str
    quotes: list[QuoteRef] = field(default_factory=list)
    inferred: bool = False
    title: str = ""
    type: RequirementType = "functional"
    nfr_category: NfrCategory | None = None
    priority: Priority = "should"
    priority_reason: str = ""
    confidence: float = 0.5
    code: str = ""
    acceptance_criteria: list[Criterion] = field(default_factory=list)


@dataclass
class DraftIssue:
    kind: IssueKind
    severity: Severity
    explanation: str
    suggestion: str
    quote: str | None = None
    requirement_codes: list[str] = field(default_factory=list)


@dataclass
class DraftStory:
    requirement_code: str
    role: str
    goal: str
    benefit: str
    priority: Priority
    criteria: list[Criterion]


@dataclass
class DraftQuestion:
    question: str
    why: str
    priority: Severity
    issue_index: int | None


@dataclass
class AnalysisDraft:
    requirements: list[DraftRequirement]
    issues: list[DraftIssue]
    stories: list[DraftStory]
    overview: OverviewResult | None
    questions: list[DraftQuestion]
