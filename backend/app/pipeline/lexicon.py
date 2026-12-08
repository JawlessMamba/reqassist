"""Vague-terms lexicon (spec §5.3 step 6a), English + Roman Urdu. Rule-based and free."""

from __future__ import annotations

import re
from dataclasses import dataclass

ENGLISH = [
    "fast",
    "faster",
    "quick",
    "quickly",
    "speedy",
    "responsive",
    "instant",
    "instantly",
    "real-time",
    "real time",
    "easy",
    "easily",
    "simple",
    "simply",
    "user-friendly",
    "user friendly",
    "intuitive",
    "seamless",
    "smooth",
    "secure",
    "safe",
    "robust",
    "reliable",
    "stable",
    "scalable",
    "flexible",
    "efficient",
    "modern",
    "nice",
    "beautiful",
    "attractive",
    "good",
    "best",
    "better",
    "optimal",
    "minimal",
    "lightweight",
    "high quality",
    "high-quality",
    "as soon as possible",
    "asap",
    "etc",
    "and so on",
    "some",
    "several",
    "many",
    "a lot",
    "large number",
    "appropriate",
    "adequate",
    "sufficient",
    "reasonable",
    "approximately",
    "about",
    "state of the art",
    "state-of-the-art",
    "latest",
    "advanced",
    "professional",
    "clean",
]
ROMAN_URDU = [
    "jaldi",
    "jaldi se",
    "tez",
    "fast fast",
    "asaan",
    "aasaan",
    "aasan",
    "acha sa",
    "achha sa",
    "acha",
    "achha",
    "behtar",
    "simple sa",
    "zabardast",
    "khoobsurat",
    "kamaal",
    "theek thaak",
    "thik thak",
    "mehfooz",
    "mazboot",
    "zyada",
    "thora",
    "kuch",
    "bohat",
    "bahut",
    "jitna jaldi",
    "foran",
    "fauran",
]
# Words that only count as vague when used alone (not part of a measurable phrase like "about page").
_WEAK = {"about", "some", "good", "better", "acha", "achha", "kuch", "zyada", "thora", "bohat", "bahut", "many"}


@dataclass(frozen=True)
class LexiconHit:
    term: str
    target: int  # index into the list that was scanned


def _pattern(terms: list[str]) -> re.Pattern[str]:
    parts = sorted({re.escape(t) for t in terms}, key=len, reverse=True)
    return re.compile(r"(?<![\w-])(" + "|".join(parts) + r")(?![\w-])", re.IGNORECASE)


_PATTERN = _pattern(ENGLISH + ROMAN_URDU)
_HAS_NUMBER = re.compile(r"\d")


def scan(texts: list[str]) -> list[LexiconHit]:
    """One hit per (text, term). Statements that already contain a number are treated as measurable
    for weak terms."""
    hits: list[LexiconHit] = []
    for i, text in enumerate(texts):
        seen: set[str] = set()
        for m in _PATTERN.finditer(text):
            term = m.group(1).lower()
            if term in seen:
                continue
            if term in _WEAK and _HAS_NUMBER.search(text):
                continue
            seen.add(term)
            hits.append(LexiconHit(term=term, target=i))
    return hits
