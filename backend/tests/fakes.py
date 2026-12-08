"""Deterministic fake LLM provider: recorded-style JSON answers keyed on which prompt was sent."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from app.llm.base import Completion, Message, ProviderError, Transcript

BRIEF = (
    "12/03/2024, 10:15 pm - Ali: bhai humein ek app chahiye jismein customers order kar saken aur "
    "JazzCash se payment ho\n"
    "12/03/2024, 10:16 pm - Ali: <Media omitted>\n"
    "12/03/2024, 10:17 pm - Ali: aur app fast honi chahiye\n"
    "12/03/2024, 10:18 pm - Ali: Admin ko daily sales report chahiye\n"
)


def _numbered(text: str) -> list[int]:
    return [int(m) for m in re.findall(r"^(\d+)\. ", text, re.MULTILINE)]


def _codes(text: str) -> list[str]:
    return re.findall(r"^((?:FR|NFR|CON|BR)-\d{3})", text, re.MULTILINE)


def answer_for(prompt: str) -> dict[str, object]:
    if "Identify the language" in prompt:
        return {"language": "roman_urdu"}
    if "Extract every distinct software requirement" in prompt:
        return {
            "candidates": [
                {
                    "statement": "The system shall allow customers to place orders.",
                    "quote": "customers order kar saken",
                    "source_index": 1,
                    "inferred": False,
                },
                {
                    "statement": "The system shall accept payments through JazzCash.",
                    "quote": "JazzCash se payment ho",
                    "source_index": 1,
                    "inferred": False,
                },
                {
                    "statement": "The system shall respond quickly to user actions.",
                    "quote": "app fast honi chahiye",
                    "source_index": 1,
                    "inferred": False,
                },
                {
                    "statement": "The system shall provide admins a daily sales report.",
                    "quote": "Admin ko daily sales report chahiye",
                    "source_index": 1,
                    "inferred": False,
                },
                {
                    "statement": "The system shall let users chat with an AI assistant.",
                    "quote": "AI chatbot bhi ho",
                    "source_index": 1,
                    "inferred": False,
                },  # not in source
            ]
        }
    if "candidate requirements extracted from overlapping chunks" in prompt:
        return {"requirements": []}
    if "Classify each numbered requirement" in prompt:
        body = prompt.split("<client_input>")[1]
        items = []
        for i in _numbered(body):
            line = re.search(rf"^{i}\. (.*)$", body, re.MULTILINE)
            text = line.group(1).lower() if line else ""
            nfr = "quickly" in text or "fast" in text
            items.append(
                {
                    "index": i,
                    "title": f"Requirement {i}",
                    "type": "non_functional" if nfr else "functional",
                    "nfr_category": "performance" if nfr else None,
                    "priority": "must" if "jazzcash" in text else "should",
                    "priority_reason": "test",
                    "confidence": 0.9,
                }
            )
        return {"items": items}
    if "A keyword scan flagged possibly vague words" in prompt:
        body = prompt.split("<client_input>")[1]
        return {
            "findings": [
                {
                    "hit_index": i,
                    "is_ambiguous": True,
                    "severity": "medium",
                    "explanation": "Not measurable.",
                    "suggestion": "95% of screens load in under 2 seconds on 4G.",
                }
                for i in _numbered(body)
            ]
        }
    if "Review the requirement list below for (1) missing information" in prompt:
        return {
            "issues": [
                {
                    "kind": "missing_info",
                    "severity": "high",
                    "quote": None,
                    "explanation": "Platforms are not stated.",
                    "suggestion": "Ask which platforms are needed.",
                    "requirement_codes": [],
                },
            ]
        }
    if "Write user stories for the requirements below" in prompt:
        body = prompt.split("<client_input>")[1]
        stories, nfr = [], []
        for code in _codes(body):
            crit = [
                {"given": "a user", "when": "they act", "then": "it works"},
                {"given": "bad input", "when": "they submit", "then": "an error shows"},
            ]
            if code.startswith("FR"):
                stories.append(
                    {
                        "requirement_code": code,
                        "role": "customer",
                        "goal": f"to use {code}",
                        "benefit": "I get value",
                        "priority": "should",
                        "acceptance_criteria": crit,
                    }
                )
            elif code.startswith("NFR"):
                nfr.append({"requirement_code": code, "acceptance_criteria": crit[:1]})
        return {"stories": stories, "nfr_criteria": nfr}
    if "Write the project overview and the clarifying questions" in prompt:
        return {
            "summary": "A food ordering app for a restaurant with JazzCash payments and admin reports.",
            "goals": ["Take orders online"],
            "stakeholders": ["Owner", "Customers"],
            "user_roles": [{"name": "Customer", "description": "Orders food"}],
            "assumptions": [],
            "constraints": [],
            "out_of_scope": [],
            "glossary": [{"term": "JazzCash", "definition": "A Pakistani mobile wallet."}],
            "questions": [
                {
                    "question": "Which platforms do you need at launch?",
                    "why": "Affects cost.",
                    "priority": "high",
                    "related_issue_index": 0,
                },
                {
                    "question": "How fast should screens load?",
                    "why": "Needed for testing.",
                    "priority": "medium",
                    "related_issue_index": None,
                },
            ],
        }
    if "Update the requirement list by returning OPERATIONS" in prompt:
        body = prompt.split("CURRENT REQUIREMENTS:")[1]
        locked = re.findall(r"^((?:FR|NFR)-\d{3}) \[LOCKED\]", body, re.MULTILINE)
        free = [c for c in re.findall(r"^((?:FR|NFR)-\d{3}) \[", body, re.MULTILINE) if c not in locked]
        ops: list[dict[str, object]] = [
            {
                "op": "add",
                "requirement": {
                    "title": "Android app",
                    "statement": "The system shall run on Android.",
                    "type": "functional",
                    "nfr_category": None,
                    "priority": "must",
                    "quote": "sirf Android",
                    "inferred": False,
                },
                "reason": "answer",
            },
            {"op": "resolve_issue", "issue_index": 0, "reason": "answered"},
        ]
        if free:
            ops.append(
                {
                    "op": "update",
                    "target_code": free[0],
                    "requirement": {
                        "title": "Updated",
                        "statement": "The system shall do the updated thing.",
                        "type": "functional",
                        "nfr_category": None,
                        "priority": "must",
                        "quote": "",
                        "inferred": False,
                    },
                    "reason": "answer",
                }
            )
        for code in locked:
            ops.append(
                {
                    "op": "update",
                    "target_code": code,
                    "requirement": {
                        "title": "Should not apply",
                        "statement": "The system shall overwrite the analyst edit.",
                        "type": "functional",
                        "nfr_category": None,
                        "priority": "must",
                        "quote": "",
                        "inferred": False,
                    },
                    "reason": "x",
                }
            )
        return {"operations": ops}
    if "Return valid JSON matching the schema" in prompt:
        return {"language": "english"}
    raise AssertionError(f"unexpected prompt: {prompt[:120]}")


@dataclass
class FakeChat:
    name: str = "groq"
    trains_on_data: bool = False
    calls: list[str] = field(default_factory=list)
    errors: list[ProviderError] = field(default_factory=list)  # raised in order before answering
    raw: list[str] = field(default_factory=list)  # raw text answers to return in order (override)

    def complete(
        self, messages: list[Message], *, model: str, temperature: float, max_tokens: int, json_mode: bool = True
    ) -> Completion:
        self.calls.append(model)
        if self.errors:
            raise self.errors.pop(0)
        if self.raw:
            text = self.raw.pop(0)
        else:
            user = next(m.content for m in reversed(messages) if m.role == "user")
            text = json.dumps(answer_for(user))
        return Completion(text=text, model=model, provider=self.name, tokens_in=100, tokens_out=50, latency_ms=5)


def fake_transcriber(audio: bytes, filename: str) -> Transcript:
    return Transcript(
        text="bhai humein Android app chahiye", language="urdu", duration_seconds=4.2, model="whisper-large-v3-turbo"
    )
