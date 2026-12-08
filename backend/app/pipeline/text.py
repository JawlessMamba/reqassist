"""Text normalization helpers: WhatsApp cleanup, whitespace, word counts, cheap language guess."""

from __future__ import annotations

import re
import unicodedata

# "12/03/2024, 10:15 pm - Ali: msg"  |  "[12/03/24, 10:15:32 PM] Ali: msg"  |  "2024-03-12 22:15 - Ali: msg"
_WA_PREFIXES = [
    re.compile(
        r"^\[?\d{1,4}[/.\-]\d{1,2}[/.\-]\d{1,4},?\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s?[APap]\.?[Mm]\.?)?\]?\s*(?:-\s*)?"
    ),
]
_WA_NOISE = re.compile(
    r"^(?:<media omitted>|<attached:.*>|image omitted|video omitted|audio omitted|sticker omitted|"
    r"document omitted|gif omitted|this message was deleted|you deleted this message|null|"
    r"messages and calls are end-to-end encrypted.*|.*\bcreated group\b.*|.*\badded\b .* to the group.*|"
    r".*changed the subject.*|.*\bleft\b$|missed (?:voice|video) call)$",
    re.IGNORECASE,
)
_SPEAKER_NOISE = re.compile(r"^([^:]{1,40}):\s*(<media omitted>|<attached:.*>|this message was deleted|null)\s*$", re.I)
_URDU_SCRIPT = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
_ROMAN_URDU_MARKERS = re.compile(
    r"\b(hai|hain|nahi|nahin|chahiye|kar|karna|karo|kya|kia|aur|mein|main|humein|hamein|bhai|yaar|ki|ka|ke|"
    r"jaldi|asaan|acha|achha|sakta|sakte|saken|wala|wali|hona|hoga|hogi|abhi|kab|kaise|kyun|thora|zyada|"
    r"lekin|magar|bhi|sirf|sab|apna|apni|wo|woh|ye|yeh|se|ko|par)\b",
    re.IGNORECASE,
)


def normalize_whitespace(text: str) -> str:
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n").replace(" ", " ")
    text = text.replace("‎", "").replace("‏", "")  # LTR/RTL marks from WhatsApp exports
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def looks_like_whatsapp(text: str) -> bool:
    lines = [ln for ln in text.splitlines() if ln.strip()][:40]
    if not lines:
        return False
    hits = sum(1 for ln in lines if any(p.match(ln.strip()) for p in _WA_PREFIXES))
    return hits >= max(2, len(lines) // 3)


def clean_whatsapp(text: str) -> str:
    """Strip timestamps and system/media lines; keep speaker names (spec §5.3 Ingest)."""
    out: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        for p in _WA_PREFIXES:
            line = p.sub("", line, count=1)
        line = line.strip()
        if not line or _WA_NOISE.match(line) or _SPEAKER_NOISE.match(line):
            continue
        speaker, sep, rest = line.partition(": ")
        if sep and len(speaker) <= 40 and _WA_NOISE.match(rest.strip()):
            continue
        out.append(line)
    return "\n".join(out)


def clean_text(text: str) -> str:
    text = normalize_whitespace(text)
    if looks_like_whatsapp(text):
        text = clean_whatsapp(text)
    return normalize_whitespace(text)


def word_count(text: str | None) -> int:
    return len(text.split()) if text else 0


def guess_language(text: str) -> str | None:
    """Cheap deterministic guess; the 8B/20B model is only asked when this is unsure."""
    sample = text[:1000]
    letters = sum(ch.isalpha() for ch in sample) or 1
    urdu_ratio = len(_URDU_SCRIPT.findall(sample)) / letters
    if urdu_ratio > 0.6:
        return "urdu"
    words = re.findall(r"[A-Za-z]+", sample)
    if urdu_ratio > 0.1:
        return "mixed"
    if not words:
        return None
    ru = len(_ROMAN_URDU_MARKERS.findall(sample)) / len(words)
    if ru < 0.03:
        return "english"
    if ru > 0.25:
        return "roman_urdu"
    return None  # ambiguous: ask the model
