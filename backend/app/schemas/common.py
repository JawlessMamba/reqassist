"""Enums shared by API and LLM schemas (mirror the Postgres enums in 0001_init.sql)."""

from __future__ import annotations

from typing import Literal

RequirementType = Literal["functional", "non_functional", "constraint", "business_rule"]
NfrCategory = Literal[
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
Priority = Literal["must", "should", "could", "wont"]
ReviewStatus = Literal["draft", "approved", "rejected"]
IssueKind = Literal["ambiguity", "missing_info", "conflict", "assumption"]
Severity = Literal["low", "medium", "high"]
IssueStatus = Literal["open", "resolved", "dismissed"]
QuestionStatus = Literal["open", "answered", "skipped"]
ProjectStatus = Literal["draft", "analyzing", "ready", "archived"]
SourceKind = Literal["text", "document", "audio"]
SourceStatus = Literal["uploaded", "processing", "ready", "failed"]
Language = Literal["english", "urdu", "roman_urdu", "mixed", "unknown"]
RunMode = Literal["initial", "refine"]
RunStatus = Literal["queued", "running", "succeeded", "failed"]
ExportFormat = Literal["pdf", "docx", "md", "csv", "json"]

CODE_PREFIX: dict[str, str] = {
    "functional": "FR",
    "non_functional": "NFR",
    "constraint": "CON",
    "business_rule": "BR",
}

# Stage names shown in the UI stepper (spec §3.1).
STAGES: list[tuple[str, str]] = [
    ("reading", "Reading"),
    ("extracting", "Extracting"),
    ("classifying", "Classifying"),
    ("quality", "Checking quality"),
    ("stories", "Writing stories"),
    ("summarizing", "Summarizing"),
]
