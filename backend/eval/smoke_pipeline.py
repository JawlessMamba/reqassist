"""Live smoke test of the AI pipeline (no database): runs every stage on one brief with the real models
and prints counts, timings, tokens and schema validity. Uses GROQ_API_KEY from backend/.env.

    cd backend && uv run python -m eval.smoke_pipeline [path/to/brief.txt]
"""

from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.llm.base import Message
from app.llm.factory import build_router
from app.llm.usage import RunUsage
from app.pipeline import stages
from app.pipeline.chunk import SourceText, build_chunks
from app.pipeline.models import StageContext
from app.pipeline.text import clean_text
from app.prompts.loader import load_prompt

DEFAULT = Path(__file__).parent / "data" / "briefs" / "wa_food_delivery.txt"


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    text = clean_text(path.read_text(encoding="utf-8"))
    settings = get_settings()
    configure_logging("INFO")  # per-call JSON logs go to stderr
    usage = RunUsage()
    ctx = StageContext(build_router(settings), usage, True, Message("system", load_prompt("system").text))
    sources = [SourceText(id="s1", title=path.stem, text=text)]
    t: dict[str, float] = {}
    t0 = time.perf_counter()

    chunks = build_chunks(sources)
    cands = stages.extract(ctx, chunks)
    reqs = stages.merge(ctx, cands, sources, multi_chunk=len(chunks) > 1)
    t["extract+merge"] = time.perf_counter() - t0
    s = time.perf_counter()
    stages.classify(ctx, reqs)
    stages.assign_codes(reqs)
    t["classify"] = time.perf_counter() - s
    s = time.perf_counter()
    issues = stages.quality(ctx, reqs)
    t["quality"] = time.perf_counter() - s
    s = time.perf_counter()
    with ThreadPoolExecutor(max_workers=1) as pool:  # same overlap as services/analysis.py
        summary_job = pool.submit(stages.overview, ctx, sources, reqs, issues)
        stories = stages.stories(ctx, reqs, roles=[])
        overview, questions = summary_job.result()
    t["stories+overview"] = time.perf_counter() - s
    total = time.perf_counter() - t0

    print(f"\nbrief: {path.name}  words={len(text.split())}  chunks={len(chunks)}")
    for r in reqs:
        flag = " (inferred)" if r.inferred else ""
        print(f"  {r.code:8} [{r.priority:6}] {r.statement}{flag}")
        if r.quotes:
            print(f"           quote: {r.quotes[0].quote!r}")
    print(f"\nissues ({len(issues)}):")
    for i in issues:
        print(f"  [{i.severity}] {i.kind}: {i.explanation} -> {i.suggestion}")
    print(f"\nstories: {len(stories)}  questions: {len(questions)}")
    for q in questions[:5]:
        print(f"  [{q.priority}] {q.question}")
    print(f"\nsummary: {overview.summary}")
    print(
        "\n"
        + json.dumps(
            {
                "seconds_total": round(total, 1),
                "seconds_by_stage": {k: round(v, 1) for k, v in t.items()},
                "llm_calls": usage.llm_calls,
                "tokens_in": usage.tokens_in,
                "tokens_out": usage.tokens_out,
                "models": usage.models,
                "schema_valid_first": usage.valid_first_try,
                "repaired": usage.repaired,
                "invalid": usage.invalid,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
