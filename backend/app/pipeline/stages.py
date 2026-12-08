"""AI pipeline stages (spec §5.3 steps 3-8). Pure functions over typed data; no database access."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import TypeVar

from app.llm.base import Message
from app.pipeline import lexicon
from app.pipeline.chunk import Chunk, SourceText
from app.pipeline.models import (
    DraftIssue,
    DraftQuestion,
    DraftRequirement,
    DraftStory,
    QuoteRef,
    StageContext,
)
from app.pipeline.quotes import THRESHOLD, find_quote
from app.prompts.loader import load_prompt
from app.schemas.common import CODE_PREFIX
from app.schemas.llm import (
    AmbiguityResult,
    Candidate,
    ClassifyResult,
    ExtractResult,
    GapsResult,
    LanguageResult,
    MergeResult,
    OverviewResult,
    StoriesResult,
)

A = TypeVar("A")
B = TypeVar("B")

CLASSIFY_BATCH = 20
STORY_BATCH = 6
AMBIGUITY_BATCH = 15
PARALLEL = 3  # concurrent calls; the router spreads them across models' per-minute budgets


def parallel_map(fn: Callable[[A], B], items: Sequence[A], workers: int = PARALLEL) -> list[B]:
    if len(items) <= 1:
        return [fn(i) for i in items]
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as pool:
        return list(pool.map(fn, items))


def batched(items: Sequence[A], size: int) -> list[list[A]]:
    return [list(items[i : i + size]) for i in range(0, len(items), size)]


def _messages(ctx: StageContext, name: str, **values: str) -> list[Message]:
    prompt = load_prompt(name)
    ctx.usage.record_prompt(name, prompt.version)
    return [ctx.system, Message("user", prompt.render(**values))]


def _norm_statement(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", re.sub(r"\s+", " ", s.lower())).strip()


# ---------------------------------------------------------------- language detection (ingest)
def detect_language(ctx: StageContext, text: str) -> str:
    result = ctx.router.complete_json(
        _messages(ctx, "detect_language", text=text[:1000]),
        LanguageResult,
        tier="small",
        temperature=0.0,
        max_tokens=200,
        confidential=ctx.confidential,
        usage=ctx.usage,
    )
    return result.language


# ---------------------------------------------------------------- 3. extract
def extract(ctx: StageContext, chunks: list[Chunk]) -> list[Candidate]:
    def one(chunk: Chunk) -> list[Candidate]:
        res = ctx.router.complete_json(
            _messages(ctx, "extract", chunk_text=chunk.text),
            ExtractResult,
            tier="large",
            temperature=0.2,
            max_tokens=3000,
            confidential=ctx.confidential,
            usage=ctx.usage,
        )
        return res.candidates

    out: list[Candidate] = []
    for part in parallel_map(one, chunks):
        out.extend(part)
    return out


# ---------------------------------------------------------------- 4. merge
def merge(
    ctx: StageContext, candidates: list[Candidate], sources: list[SourceText], multi_chunk: bool
) -> list[DraftRequirement]:
    # Deterministic pre-pass: drop exact duplicates by normalized text, keeping every quote.
    by_key: dict[str, tuple[Candidate, list[tuple[str, int]]]] = {}
    for c in candidates:
        key = _norm_statement(c.statement)
        if key in by_key:
            by_key[key][1].append((c.quote, c.source_index))
        else:
            by_key[key] = (c, [(c.quote, c.source_index)])
    unique = list(by_key.values())

    if multi_chunk and len(unique) > 1:
        listing = "\n".join(
            f'{i}. {c.statement} | quote: "{quotes[0][0]}" | src {quotes[0][1]}' for i, (c, quotes) in enumerate(unique)
        )
        res = ctx.router.complete_json(
            _messages(ctx, "merge", candidates=listing),
            MergeResult,
            tier="large",
            temperature=0.2,
            max_tokens=4000,
            confidential=ctx.confidential,
            usage=ctx.usage,
        )
        merged = [
            (m.statement, list(zip(m.quotes, m.source_indexes or [1] * len(m.quotes), strict=False)), m.inferred)
            for m in res.requirements
        ]
    else:
        merged = [(c.statement, quotes, c.inferred) for c, quotes in unique]

    source_texts = [(s.id, s.text) for s in sources]
    drafts: list[DraftRequirement] = []
    for statement, quotes, inferred in merged:
        refs: list[QuoteRef] = []
        for quote, src_index in quotes:
            if not quote or not quote.strip():
                continue
            source_id, score = find_quote(quote, source_texts, preferred=src_index - 1)
            if any(r.quote == quote for r in refs):
                continue
            refs.append(QuoteRef(source_id=source_id, quote=quote.strip(), verified=score >= THRESHOLD))
        verified = [r for r in refs if r.verified]
        drafts.append(
            DraftRequirement(
                statement=statement.strip(),
                quotes=verified or refs[:1],
                # Quote not found in the source -> the requirement is treated as inferred (spec §6.2).
                inferred=inferred or not verified,
            )
        )
    return drafts


# ---------------------------------------------------------------- 5. classify + codes
def classify(ctx: StageContext, reqs: list[DraftRequirement]) -> list[DraftRequirement]:
    def one(batch: list[tuple[int, DraftRequirement]]) -> ClassifyResult:
        listing = "\n".join(
            f"{i}. {r.statement}" + (f' (client: "{r.quotes[0].quote[:200]}")' if r.quotes else "") for i, r in batch
        )
        return ctx.router.complete_json(
            _messages(ctx, "classify", requirements=listing),
            ClassifyResult,
            tier="small",
            temperature=0.2,
            max_tokens=2500,
            confidential=ctx.confidential,
            usage=ctx.usage,
        )

    indexed = list(enumerate(reqs))
    for result in parallel_map(one, batched(indexed, CLASSIFY_BATCH)):
        for item in result.items:
            if 0 <= item.index < len(reqs):
                r = reqs[item.index]
                r.title = item.title.strip()[:120]
                r.type = item.type
                r.nfr_category = item.nfr_category if item.type == "non_functional" else None
                if r.type == "non_functional" and r.nfr_category is None:
                    r.nfr_category = "usability"
                r.priority = item.priority
                r.priority_reason = item.priority_reason
                r.confidence = item.confidence
    for r in reqs:
        if not r.title:
            r.title = " ".join(re.sub(r"^The (system|project) (shall|must)\s+", "", r.statement).split()[:8])
    return reqs


def assign_codes(reqs: list[DraftRequirement], start: dict[str, int] | None = None) -> None:
    """FR-001..., NFR-001..., CON-001..., BR-001... in order (spec §5.3 step 5)."""
    counters = dict(start or {})
    order = ["functional", "non_functional", "constraint", "business_rule"]
    for t in order:
        prefix = CODE_PREFIX[t]
        for r in reqs:
            if r.type == t and not r.code:
                counters[prefix] = counters.get(prefix, 0) + 1
                r.code = f"{prefix}-{counters[prefix]:03d}"


# ---------------------------------------------------------------- 6. quality
def quality(ctx: StageContext, reqs: list[DraftRequirement]) -> list[DraftIssue]:
    texts = [r.statement + " " + " ".join(q.quote for q in r.quotes) for r in reqs]
    hits = lexicon.scan(texts)

    def ambiguity(batch: list[tuple[int, lexicon.LexiconHit]]) -> list[DraftIssue]:
        listing = "\n".join(
            f'{i}. term "{h.term}" in {reqs[h.target].code}: "{reqs[h.target].statement}"'
            + (f' (client: "{reqs[h.target].quotes[0].quote[:200]}")' if reqs[h.target].quotes else "")
            for i, h in batch
        )
        res = ctx.router.complete_json(
            _messages(ctx, "ambiguity", hits=listing),
            AmbiguityResult,
            tier="small",
            temperature=0.2,
            max_tokens=2500,
            confidential=ctx.confidential,
            usage=ctx.usage,
        )
        lookup = dict(batch)
        out: list[DraftIssue] = []
        for f in res.findings:
            hit = lookup.get(f.hit_index)
            if hit is None or not f.is_ambiguous:
                continue
            r = reqs[hit.target]
            out.append(
                DraftIssue(
                    kind="ambiguity",
                    severity=f.severity,
                    explanation=f.explanation or f'"{hit.term}" is not measurable.',
                    suggestion=f.suggestion,
                    quote=r.quotes[0].quote if r.quotes else hit.term,
                    requirement_codes=[r.code],
                )
            )
        return out

    def gaps(_: int) -> list[DraftIssue]:
        listing = "\n".join(
            f"{r.code} {r.statement}" + (f' (client: "{r.quotes[0].quote[:160]}")' if r.quotes else "") for r in reqs
        )
        res = ctx.router.complete_json(
            _messages(ctx, "gaps", requirements=listing),
            GapsResult,
            tier="large",
            temperature=0.2,
            max_tokens=3000,
            confidential=ctx.confidential,
            usage=ctx.usage,
        )
        valid_codes = {r.code for r in reqs}
        return [
            DraftIssue(
                kind=i.kind,
                severity=i.severity,
                explanation=i.explanation,
                suggestion=i.suggestion,
                quote=i.quote,
                requirement_codes=[c for c in i.requirement_codes if c in valid_codes],
            )
            for i in res.issues
            if i.kind in ("missing_info", "conflict", "assumption")
        ]

    jobs: list[Callable[[], list[DraftIssue]]] = [lambda: gaps(0)]
    for b in batched(list(enumerate(hits)), AMBIGUITY_BATCH):
        jobs.append(lambda b=b: ambiguity(b))  # type: ignore[misc]
    results = parallel_map(lambda job: job(), jobs)
    issues = [i for part in results[1:] for i in part] + results[0]
    rank = {"high": 0, "medium": 1, "low": 2}
    issues.sort(key=lambda i: rank[i.severity])
    # Ambiguity: one issue per requirement (the most severe; other vague terms are folded into its quote).
    # Gaps/conflicts: one per (requirement set, explanation).
    by_key: dict[tuple[str, ...], DraftIssue] = {}
    deduped: list[DraftIssue] = []
    for i in issues:
        codes = ",".join(sorted(i.requirement_codes))
        key = (i.kind, codes) if i.kind == "ambiguity" and codes else (i.kind, codes, i.explanation[:60].lower())
        kept = by_key.get(key)
        if kept is None:
            by_key[key] = i
            deduped.append(i)
        elif i.kind == "ambiguity" and i.quote and kept.quote and i.quote.lower() not in kept.quote.lower():
            kept.quote = f"{kept.quote}; {i.quote}"
    return deduped


# ---------------------------------------------------------------- 7. stories
def stories(ctx: StageContext, reqs: list[DraftRequirement], roles: list[str]) -> list[DraftStory]:
    targets = [r for r in reqs if r.type in ("functional", "non_functional")]
    by_code = {r.code: r for r in targets}

    def one(batch: list[DraftRequirement]) -> StoriesResult:
        listing = "\n".join(
            f"{r.code} [{r.priority}] {r.statement}" + (f' (client: "{r.quotes[0].quote[:160]}")' if r.quotes else "")
            for r in batch
        )
        return ctx.router.complete_json(
            _messages(ctx, "stories", requirements=listing, roles=", ".join(roles) or "infer from the requirements"),
            StoriesResult,
            tier="bulk",
            temperature=0.4,
            max_tokens=4500,
            confidential=ctx.confidential,
            usage=ctx.usage,
        )

    def collect(results: list[StoriesResult], acc: list[DraftStory]) -> None:
        for res in results:
            for s in res.stories:
                r = by_code.get(s.requirement_code)
                if r is None or r.type != "functional":
                    continue
                if sum(1 for x in acc if x.requirement_code == r.code) >= 3:
                    continue
                acc.append(
                    DraftStory(
                        requirement_code=r.code,
                        role=s.role,
                        goal=s.goal,
                        benefit=s.benefit,
                        priority=s.priority,
                        criteria=s.acceptance_criteria,
                    )
                )
            for n in res.nfr_criteria:
                r = by_code.get(n.requirement_code)
                if r is not None and r.type == "non_functional" and not r.acceptance_criteria:
                    r.acceptance_criteria = n.acceptance_criteria[:5]

    out: list[DraftStory] = []
    collect(parallel_map(one, batched(targets, STORY_BATCH)), out)
    # Every functional requirement needs 1-3 stories: one retry pass for any the model skipped.
    missing = [r for r in targets if r.type == "functional" and not any(s.requirement_code == r.code for s in out)]
    missing += [r for r in targets if r.type == "non_functional" and not r.acceptance_criteria]
    if missing:
        collect(parallel_map(one, batched(missing, STORY_BATCH)), out)
    order = {r.code: i for i, r in enumerate(targets)}
    out.sort(key=lambda s: order.get(s.requirement_code, 0))
    return out


def regenerate_stories(ctx: StageContext, req: DraftRequirement, roles: list[str]) -> list[DraftStory]:
    return stories(ctx, [req], roles)


# ---------------------------------------------------------------- 8. overview + questions
def overview(
    ctx: StageContext, sources: list[SourceText], reqs: list[DraftRequirement], issues: list[DraftIssue]
) -> tuple[OverviewResult, list[DraftQuestion]]:
    excerpt = "\n\n".join(f"### SOURCE {n}: {s.title}\n{s.text}" for n, s in enumerate(sources, 1))[:5000]
    req_list = "\n".join(f"{r.code} [{r.priority}] {r.statement}" for r in reqs)[:6000]
    issue_list = "\n".join(f"{i}. [{iss.severity}] {iss.kind}: {iss.explanation}" for i, iss in enumerate(issues[:25]))
    res = ctx.router.complete_json(
        _messages(ctx, "overview", excerpt=excerpt, requirements=req_list, issues=issue_list or "(none)"),
        OverviewResult,
        tier="large",
        temperature=0.3,
        max_tokens=3500,
        confidential=ctx.confidential,
        usage=ctx.usage,
    )
    rank = {"high": 0, "medium": 1, "low": 2}
    questions = [
        DraftQuestion(
            question=q.question,
            why=q.why,
            priority=q.priority,
            issue_index=q.related_issue_index
            if q.related_issue_index is not None and 0 <= q.related_issue_index < min(len(issues), 25)
            else None,
        )
        for q in res.questions[:12]
    ]
    questions.sort(key=lambda q: rank[q.priority])
    return res, questions
