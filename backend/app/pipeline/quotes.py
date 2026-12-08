"""Quote verification (spec §6.2 Prompt injection, §8.5): a quote must exist in the source text
(fuzzy match >= 0.9), otherwise the item is marked inferred."""

from __future__ import annotations

import re
import unicodedata

from rapidfuzz import fuzz

THRESHOLD = 90.0


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"[‘’“”\"'`]", "", text)
    return re.sub(r"\s+", " ", text).strip()


_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|…)\s*")


def _score_one(q: str, s: str) -> float:
    if not q or not s:
        return 0.0
    if q in s:
        return 100.0
    if len(q) > len(s):
        return float(fuzz.ratio(q, s))
    return float(fuzz.partial_ratio(q, s))


def quote_score(quote: str, source: str) -> float:
    s = _norm(source)
    # Models sometimes elide the middle of a quote with "..."; every piece must still be verbatim.
    parts = [_norm(p) for p in _ELLIPSIS.split(quote) if p.strip()]
    if not parts:
        return 0.0
    return min(_score_one(p, s) for p in parts)


def find_quote(quote: str, sources: list[tuple[str, str]], preferred: int | None = None) -> tuple[str | None, float]:
    """Return (source_id, score) of the best-matching source. `sources` is [(source_id, text)];
    `preferred` is a 0-based index tried first (the model's source_index)."""
    if not quote.strip():
        return None, 0.0
    order = list(range(len(sources)))
    if preferred is not None and 0 <= preferred < len(sources):
        order.remove(preferred)
        order.insert(0, preferred)
    best: tuple[str | None, float] = (None, 0.0)
    for i in order:
        score = quote_score(quote, sources[i][1])
        if score >= THRESHOLD:
            return sources[i][0], score
        if score > best[1]:
            best = (sources[i][0], score)
    return best
