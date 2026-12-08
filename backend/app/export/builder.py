"""Builds the SRS document model once; every format renders from it (spec §5.6)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.schemas.api import Overview, QuestionOut, RequirementOut, SourceOut, SpecOut, StoryOut

NFR_ORDER = [
    "performance",
    "security",
    "usability",
    "reliability",
    "availability",
    "scalability",
    "maintainability",
    "portability",
    "compliance",
]
PRIORITY_LABEL = {"must": "Must", "should": "Should", "could": "Could", "wont": "Won't"}


@dataclass
class SrsDocument:
    project_name: str
    client_name: str
    version: str
    date: str
    overview: Overview
    functional: list[RequirementOut]
    nfr_by_category: list[tuple[str, list[RequirementOut]]]
    constraints: list[RequirementOut]
    business_rules: list[RequirementOut]
    stories_by_req: list[tuple[RequirementOut, list[StoryOut]]]
    open_questions: list[QuestionOut]
    answered_questions: list[QuestionOut]
    sources: list[SourceOut] = field(default_factory=list)
    req_by_code: dict[str, RequirementOut] = field(default_factory=dict)
    stories: list[StoryOut] = field(default_factory=list)


def build(spec: SpecOut, sources: list[SourceOut], include_rejected: bool) -> SrsDocument:
    reqs = [r for r in spec.requirements if include_rejected or r.review_status != "rejected"]
    keep_ids = {r.id for r in reqs}
    stories = [
        s
        for s in spec.stories
        if (include_rejected or s.review_status != "rejected") and (s.requirement_id in keep_ids)
    ]
    nfrs = [r for r in reqs if r.type == "non_functional"]
    by_cat = [(c, [r for r in nfrs if r.nfr_category == c]) for c in NFR_ORDER]
    stories_by_req = [(r, [s for s in stories if s.requirement_id == r.id]) for r in reqs if r.type == "functional"]
    version = f"v{spec.current_run.version}" if spec.current_run else "draft"
    return SrsDocument(
        project_name=spec.project.name,
        client_name=spec.project.client_name or "",
        version=version,
        date=datetime.now(UTC).strftime("%d %B %Y"),
        overview=spec.overview or Overview(),
        functional=[r for r in reqs if r.type == "functional"],
        nfr_by_category=[(c, items) for c, items in by_cat if items],
        constraints=[r for r in reqs if r.type == "constraint"],
        business_rules=[r for r in reqs if r.type == "business_rule"],
        stories_by_req=[(r, ss) for r, ss in stories_by_req if ss],
        open_questions=[q for q in spec.questions if q.status == "open"],
        answered_questions=[q for q in spec.questions if q.status == "answered"],
        sources=[s for s in sources if s.included],
        req_by_code={r.code: r for r in reqs},
        stories=stories,
    )


def story_sentence(s: StoryOut) -> str:
    return f"As a {s.role}, I want {s.goal}, so that {s.benefit}."
