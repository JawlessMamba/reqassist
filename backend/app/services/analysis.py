"""Analysis runs: start (quota, one active run), background pipeline, persistence, refine, regenerate."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

from app.core.config import get_settings
from app.core.deps import CurrentMember
from app.core.errors import AppError, not_found, validation
from app.db import accounts, projects, runs, spec
from app.db.pool import transaction
from app.db.types import Conn, jsonb
from app.llm.base import Message
from app.llm.factory import get_router
from app.llm.usage import RunUsage
from app.pipeline import stages
from app.pipeline.chunk import SourceText, build_chunks
from app.pipeline.models import AnalysisDraft, DraftRequirement, DraftStory, QuoteRef, StageContext
from app.pipeline.quotes import THRESHOLD, find_quote
from app.prompts.loader import load_prompt
from app.schemas.api import IssueOut, RequirementOut
from app.schemas.common import CODE_PREFIX
from app.schemas.llm import RefineResult

log = logging.getLogger("reqassist.analysis")


def utc_day() -> date:
    # Groq's daily limits reset at 00:00 UTC = 05:00 PKT, so our per-user quota uses the same day.
    return datetime.now(UTC).date()


def resets_at() -> datetime:
    return datetime.combine(utc_day() + timedelta(days=1), datetime.min.time(), tzinfo=UTC)


def make_context(confidential: bool, usage: RunUsage) -> StageContext:
    system = load_prompt("system")
    usage.record_prompt("system", system.version)
    return StageContext(
        router=get_router(), usage=usage, confidential=confidential, system=Message("system", system.text)
    )


# ================================================================ start
def start_analysis(member: CurrentMember, project_id: UUID, mode: str) -> UUID:
    settings = get_settings()
    with transaction() as conn:
        project = projects.get_project(conn, member.org_id, project_id, for_update=True)
        if project is None:
            raise not_found("Project")
        if project.status == "archived":
            raise validation("This project is archived. Restore it before analyzing.")
        ready = projects.ready_sources(conn, member.org_id, project_id)
        if mode == "initial" and not ready:
            raise validation("Add at least one source with text before analyzing.")
        if mode == "refine":
            if project.current_run_id is None:
                raise validation("Run an analysis first, then refine it with your answers.")
            answered = [q for q in spec.list_questions(conn, member.org_id, project_id) if q.status == "answered"]
            last = runs.last_succeeded(conn, member.org_id, project_id)
            new_sources = projects.ready_sources(
                conn, member.org_id, project_id, since=last.finished_at if last else None
            )
            if not answered and not new_sources:
                raise validation("Answer at least one clarifying question or add a new source before refining.")
        if runs.active_run(conn, member.org_id, project_id):
            raise AppError("CONFLICT", "An analysis is already running for this project.", 409)
        if not accounts.try_consume_analysis(
            conn, member.org_id, member.user_id, utc_day(), settings.daily_analysis_limit
        ):
            raise AppError(
                "QUOTA_EXCEEDED",
                f"Daily AI limit reached ({settings.daily_analysis_limit} analyses). Resets at 05:00 PKT.",
                429,
                {"limit": settings.daily_analysis_limit, "resets_at": resets_at().isoformat()},
            )
        run_id = runs.create_run(conn, member.org_id, project_id, member.user_id, mode)
        projects.update_project(conn, member.org_id, project_id, {"status": "analyzing"})
        accounts.audit(
            conn,
            org_id=member.org_id,
            user_id=member.user_id,
            action="analysis.start",
            entity="project",
            entity_id=project_id,
            metadata={"run_id": str(run_id), "mode": mode},
        )
    return run_id


# ================================================================ background run
class _Progress:
    def __init__(self, run_id: UUID) -> None:
        self.run_id = run_id
        self.timings: dict[str, int] = {}
        self._stage: str | None = None
        self._t = time.perf_counter()

    def __call__(self, stage: str) -> None:
        now = time.perf_counter()
        if self._stage:
            self.timings[self._stage] = int((now - self._t) * 1000)
        self._stage, self._t = stage, now
        with transaction() as conn:
            runs.update_run(conn, self.run_id, {"stage": stage, "stage_timings": self.timings})

    def close(self) -> None:
        if self._stage:
            self.timings[self._stage] = int((time.perf_counter() - self._t) * 1000)


def run_analysis(run_id: UUID, org_id: UUID, project_id: UUID, user_id: UUID, mode: str) -> None:
    """Runs in a background thread. Never raises: failures are recorded on the run row."""
    started = time.perf_counter()
    usage = RunUsage()
    progress = _Progress(run_id)
    status, error, error_code = "failed", None, None
    counts: dict[str, int] = {}
    try:
        with transaction() as conn:
            runs.update_run(conn, run_id, {"status": "running", "started_at": datetime.now(UTC)})
        progress("reading")
        with transaction() as conn:
            project = projects.get_project(conn, org_id, project_id)
            if project is None:
                raise not_found("Project")
            rows = projects.ready_sources(conn, org_id, project_id)
        sources = [SourceText(id=str(r["id"]), title=r["title"], text=r["raw_text"]) for r in rows]
        ctx = make_context(project.confidential, usage)
        if mode == "initial":
            counts = _run_initial(ctx, run_id, org_id, project_id, sources, progress)
        else:
            counts = _run_refine(ctx, run_id, org_id, project_id, sources, progress)
        status = "succeeded"
    except AppError as exc:
        error, error_code = exc.message, exc.code
        log.warning("analysis_failed", extra={"run_id": str(run_id), "code": exc.code})
    except Exception:
        error, error_code = "Something went wrong during analysis. Please try again.", "INTERNAL"
        log.exception("analysis_crashed", extra={"run_id": str(run_id)})
    finally:
        progress.close()
        _finish(run_id, org_id, project_id, user_id, status, error, error_code, counts, usage, progress, started)


def _finish(
    run_id: UUID,
    org_id: UUID,
    project_id: UUID,
    user_id: UUID,
    status: str,
    error: str | None,
    error_code: str | None,
    counts: dict[str, int],
    usage: RunUsage,
    progress: _Progress,
    started: float,
) -> None:
    try:
        with transaction() as conn:
            runs.update_run(
                conn,
                run_id,
                {
                    "status": status,
                    "error": error,
                    "error_code": error_code,
                    "finished_at": datetime.now(UTC),
                    "latency_ms": int((time.perf_counter() - started) * 1000),
                    "tokens_in": usage.tokens_in,
                    "tokens_out": usage.tokens_out,
                    "llm_calls": usage.llm_calls,
                    "models": usage.models,
                    "provider": ",".join(usage.providers) or None,
                    "prompt_versions": usage.prompt_versions,
                    "stage_timings": progress.timings,
                    "counts": {
                        **counts,
                        "schema_valid_first": usage.valid_first_try,
                        "schema_repaired": usage.repaired,
                        "schema_invalid": usage.invalid,
                    },
                    **({"stage": "done"} if status == "succeeded" else {}),
                },
            )
            project = projects.get_project(conn, org_id, project_id)
            if project is not None:
                fields: dict[str, Any] = {
                    "status": "ready" if (status == "succeeded" or project.current_run_id) else "draft"
                }
                if status == "succeeded":
                    fields["current_run_id"] = run_id
                projects.update_project(conn, org_id, project_id, fields)
            accounts.add_usage(
                conn,
                org_id,
                user_id,
                utc_day(),
                llm_calls=usage.llm_calls,
                tokens_in=usage.tokens_in,
                tokens_out=usage.tokens_out,
            )
            if status != "succeeded":
                accounts.refund_analysis(conn, org_id, user_id, utc_day())
            accounts.audit(
                conn,
                org_id=org_id,
                user_id=user_id,
                action=f"analysis.{status}",
                entity="analysis_run",
                entity_id=run_id,
                metadata={"tokens": usage.tokens_in + usage.tokens_out, "calls": usage.llm_calls},
            )
    except Exception:
        log.exception("analysis_finish_failed", extra={"run_id": str(run_id)})


# ================================================================ initial mode
def _run_initial(
    ctx: StageContext,
    run_id: UUID,
    org_id: UUID,
    project_id: UUID,
    sources: list[SourceText],
    progress: Callable[[str], None],
) -> dict[str, int]:
    if not sources:
        raise validation("No included sources with text. Add or include a source first.")
    with transaction() as conn:
        start_numbers = spec.kept_numbers(conn, project_id)

    progress("extracting")
    chunks = build_chunks(sources)
    candidates = stages.extract(ctx, chunks)
    reqs = stages.merge(ctx, candidates, sources, multi_chunk=len(chunks) > 1)
    if not reqs:
        raise AppError(
            "VALIDATION_ERROR",
            "No software requirements were found in these sources. Add more detail and try again.",
            422,
        )

    progress("classifying")
    stages.classify(ctx, reqs)
    stages.assign_codes(reqs, start_numbers)

    progress("quality")
    issues = stages.quality(ctx, reqs)

    progress("stories")
    # The overview does not depend on the stories: start it first so it reserves large-model tokens before
    # the story batches fill the per-minute buckets, and both finish in about the time of the slower one.
    with ThreadPoolExecutor(max_workers=1) as pool:
        summary_job = pool.submit(stages.overview, ctx, sources, reqs, issues)
        stories = stages.stories(ctx, reqs, roles=[])
        progress("summarizing")
        overview, questions = summary_job.result()
    draft = AnalysisDraft(requirements=reqs, issues=issues, stories=stories, overview=overview, questions=questions)

    with transaction() as conn:
        return _persist_initial(conn, run_id, org_id, project_id, draft, start_numbers.get("US", 0))


def _refs_json(refs: list[QuoteRef]) -> list[dict[str, Any]]:
    return [{"source_id": r.source_id, "quote": r.quote, "verified": r.verified} for r in refs]


def _insert_story(
    conn: Conn, org_id: UUID, project_id: UUID, run_id: UUID, req_id: UUID, code: str, s: DraftStory
) -> None:
    spec.insert_story(
        conn,
        org_id,
        project_id,
        run_id,
        req_id,
        code,
        role=s.role,
        goal=s.goal,
        benefit=s.benefit,
        priority=s.priority,
        criteria=[c.model_dump() for c in s.criteria],
    )


def _persist_initial(
    conn: Conn, run_id: UUID, org_id: UUID, project_id: UUID, draft: AnalysisDraft, us_start: int
) -> dict[str, int]:
    """One transaction: the previous version stays current until this commits (spec Â§5.3 step 9)."""
    spec.delete_ai_requirements(conn, org_id, project_id)
    spec.delete_issues(conn, org_id, project_id, ("open", "resolved", "dismissed"))
    spec.delete_unanswered_questions(conn, org_id, project_id)

    ids: dict[str, UUID] = {}
    for r in draft.requirements:
        ids[r.code] = spec.insert_requirement(
            conn,
            org_id,
            project_id,
            run_id,
            code=r.code,
            type=r.type,
            nfr_category=r.nfr_category,
            title=r.title,
            statement=r.statement,
            priority=r.priority,
            priority_reason=r.priority_reason,
            source_refs=_refs_json(r.quotes),
            inferred=r.inferred,
            confidence=round(r.confidence, 2),
            acceptance_criteria=[c.model_dump() for c in r.acceptance_criteria],
        )
    us = us_start
    for s in draft.stories:
        us += 1
        _insert_story(conn, org_id, project_id, run_id, ids[s.requirement_code], f"US-{us:03d}", s)
    issue_ids: list[UUID] = []
    for i in draft.issues:
        issue_ids.append(
            spec.insert_issue(
                conn,
                org_id,
                project_id,
                run_id,
                kind=i.kind,
                severity=i.severity,
                quote=i.quote,
                explanation=i.explanation,
                suggestion=i.suggestion,
                requirement_id=ids.get(i.requirement_codes[0]) if i.requirement_codes else None,
                requirement_codes=i.requirement_codes,
            )
        )
    for q in draft.questions:
        spec.insert_question(
            conn,
            org_id,
            project_id,
            run_id,
            question=q.question,
            why=q.why,
            priority=q.priority,
            issue_id=issue_ids[q.issue_index] if q.issue_index is not None and q.issue_index < len(issue_ids) else None,
        )
    if draft.overview is not None:
        current = projects.get_overview(conn, org_id, project_id) or {}
        if not current.get("user_edited"):
            ov = draft.overview.model_dump(exclude={"questions"})
            ov["user_edited"] = False
            projects.update_project(conn, org_id, project_id, {"overview": jsonb(ov)})
    return {
        "requirements": len(draft.requirements),
        "stories": len(draft.stories),
        "issues": len(draft.issues),
        "questions": len(draft.questions),
    }


# ================================================================ refine mode
def _draft_from(r: RequirementOut) -> DraftRequirement:
    return DraftRequirement(
        statement=r.statement,
        title=r.title,
        type=r.type,
        nfr_category=r.nfr_category,
        priority=r.priority,
        code=r.code,
        quotes=[QuoteRef(str(q.source_id) if q.source_id else None, q.quote, q.verified) for q in r.source_refs],
    )


def _run_refine(
    ctx: StageContext,
    run_id: UUID,
    org_id: UUID,
    project_id: UUID,
    sources: list[SourceText],
    progress: Callable[[str], None],
) -> dict[str, int]:
    with transaction() as conn:
        current = spec.list_requirements(conn, org_id, project_id)
        open_issues = [i for i in spec.list_issues(conn, org_id, project_id) if i.status == "open"]
        answered = [q for q in spec.list_questions(conn, org_id, project_id) if q.status == "answered" and q.answer]
        last = runs.last_succeeded(conn, org_id, project_id)
        new_rows = projects.ready_sources(conn, org_id, project_id, since=last.finished_at if last else None)
        numbers = spec.next_numbers(conn, project_id)

    progress("extracting")
    req_list = "\n".join(
        f"{r.code}{' [LOCKED]' if r.user_edited else ''} [{r.type}/{r.priority}] {r.statement}" for r in current
    )

    def _issue_line(n: int, i: IssueOut) -> str:
        on = f" on {','.join(i.requirement_codes)}" if i.requirement_codes else ""
        return f"{n}. [{i.severity}] {i.kind}{on}: {i.explanation}"

    issue_list = "\n".join(_issue_line(n, i) for n, i in enumerate(open_issues[:30]))
    answers = "\n".join(f"Q: {q.question}\nA: {q.answer}" for q in answered[:25])
    new_text = "\n\n".join(f"### SOURCE: {r['title']}\n{r['raw_text']}" for r in new_rows)[:9000]
    prompt = load_prompt("refine")
    ctx.usage.record_prompt("refine", prompt.version)
    result = ctx.router.complete_json(
        [
            ctx.system,
            Message(
                "user",
                prompt.render(
                    requirements=req_list or "(none)",
                    issues=issue_list or "(none)",
                    answers=answers or "(none)",
                    new_sources=new_text or "(none)",
                ),
            ),
        ],
        RefineResult,
        tier="large",
        temperature=0.2,
        max_tokens=4000,
        confidential=ctx.confidential,
        usage=ctx.usage,
    )

    progress("classifying")
    by_code = {r.code: r for r in current}
    evidence = [(s.id, s.text) for s in sources] + [("answers", answers)]
    added: list[DraftRequirement] = []
    updated: list[tuple[RequirementOut, DraftRequirement]] = []
    suggestions: dict[str, str] = {}
    resolved: list[UUID] = []
    for op in result.operations:
        if op.op == "resolve_issue" and op.issue_index is not None and 0 <= op.issue_index < len(open_issues[:30]):
            resolved.append(open_issues[op.issue_index].id)
        elif op.op in ("add", "update") and op.requirement is not None:
            nr = op.requirement
            refs: list[QuoteRef] = []
            if nr.quote.strip():
                sid, score = find_quote(nr.quote, evidence)
                refs.append(QuoteRef(None if sid == "answers" else sid, nr.quote.strip(), score >= THRESHOLD))
            draft = DraftRequirement(
                statement=nr.statement,
                title=nr.title,
                type=nr.type,
                nfr_category=nr.nfr_category if nr.type == "non_functional" else None,
                priority=nr.priority,
                quotes=refs,
                inferred=nr.inferred or not any(r.verified for r in refs),
                confidence=0.8,
            )
            target = by_code.get(op.target_code or "") if op.op == "update" else None
            if target is not None and target.user_edited:
                suggestions[target.code] = nr.statement  # never overwrite the analyst's edits (US-13)
            elif target is not None:
                draft.code = target.code
                draft.quotes = [*(_draft_from(target).quotes), *refs]
                updated.append((target, draft))
            elif op.op == "add":
                added.append(draft)
        elif op.op == "no_change" and op.target_code in by_code and by_code[op.target_code].user_edited and op.reason:
            suggestions[op.target_code] = op.reason

    # Codes for new items continue after the highest ever used.
    for d in added:
        prefix = CODE_PREFIX[d.type]
        numbers[prefix] = numbers.get(prefix, 0) + 1
        d.code = f"{prefix}-{numbers[prefix]:03d}"

    progress("quality")  # quality is re-checked only for changed items through the refine call itself
    progress("stories")
    changed = added + [d for _, d in updated]
    new_stories = stages.stories(ctx, changed, roles=[]) if changed else []

    progress("summarizing")
    with transaction() as conn:
        ids: dict[str, UUID] = {}
        for d in added:
            ids[d.code] = spec.insert_requirement(
                conn,
                org_id,
                project_id,
                run_id,
                code=d.code,
                type=d.type,
                nfr_category=d.nfr_category,
                title=d.title,
                statement=d.statement,
                priority=d.priority,
                source_refs=_refs_json(d.quotes),
                inferred=d.inferred,
                confidence=d.confidence,
                acceptance_criteria=[c.model_dump() for c in d.acceptance_criteria],
            )
        for target, d in updated:
            spec.update_requirement(
                conn,
                org_id,
                target.id,
                {
                    "title": d.title,
                    "statement": d.statement,
                    "type": d.type,
                    "nfr_category": d.nfr_category,
                    "priority": d.priority,
                    "source_refs": _refs_json(d.quotes),
                    "run_id": run_id,
                    "inferred": d.inferred and target.inferred,
                    "acceptance_criteria": [c.model_dump() for c in d.acceptance_criteria]
                    or [c.model_dump() for c in target.acceptance_criteria],
                },
            )
            spec.delete_ai_stories_for(conn, org_id, target.id)
            ids[d.code] = target.id
        for code, text in suggestions.items():
            spec.update_requirement(conn, org_id, by_code[code].id, {"ai_suggestion": text[:2000]})
        us = spec.next_numbers(conn, project_id).get("US", 0)
        for s in new_stories:
            if s.requirement_code in ids:
                us += 1
                _insert_story(conn, org_id, project_id, run_id, ids[s.requirement_code], f"US-{us:03d}", s)
        for issue_id in resolved:
            spec.update_issue_status(conn, org_id, issue_id, "resolved")
    return {
        "added": len(added),
        "updated": len(updated),
        "suggestions": len(suggestions),
        "resolved_issues": len(resolved),
        "stories": len(new_stories),
    }


# ================================================================ regenerate stories (US-16)
def regenerate_stories(member: CurrentMember, requirement_id: UUID) -> UUID:
    usage = RunUsage()
    with transaction() as conn:
        found = spec.get_requirement(conn, member.org_id, requirement_id)
        if found is None:
            raise not_found("Requirement")
        project_id, req = found
        project = projects.get_project(conn, member.org_id, project_id)
        assert project
    if req.type != "functional":
        raise validation("Stories are generated for functional requirements only.")
    ctx = make_context(project.confidential, usage)
    new = stages.regenerate_stories(ctx, _draft_from(req), roles=[])
    with transaction() as conn:
        spec.delete_ai_stories_for(conn, member.org_id, requirement_id)
        us = spec.next_numbers(conn, project_id).get("US", 0)
        for s in new:
            us += 1
            spec.insert_story(
                conn,
                member.org_id,
                project_id,
                project.current_run_id,
                requirement_id,
                f"US-{us:03d}",
                role=s.role,
                goal=s.goal,
                benefit=s.benefit,
                priority=s.priority,
                criteria=[c.model_dump() for c in s.criteria],
            )
        accounts.add_usage(
            conn,
            member.org_id,
            member.user_id,
            utc_day(),
            llm_calls=usage.llm_calls,
            tokens_in=usage.tokens_in,
            tokens_out=usage.tokens_out,
        )
    return project_id
