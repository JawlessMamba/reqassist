"""Unit tests: LLM router (retries, fallback, confidential mode, repair), limiter, text helpers, chunking,
quote verification, lexicon, file detection, prompt loading."""

from __future__ import annotations

import pytest

from app.core.errors import AppError
from app.llm.base import Message, ProviderError
from app.llm.limiter import ModelLimiter
from app.llm.router import LLMRouter, parse_json
from app.pipeline import files, lexicon
from app.pipeline.chunk import SourceText, build_chunks
from app.pipeline.quotes import find_quote, quote_score
from app.pipeline.text import clean_text, guess_language
from app.prompts.loader import load_prompt
from app.schemas.llm import LanguageResult
from tests.fakes import FakeChat

MSG = [Message("system", "s"), Message("user", "Identify the language of the client text below.")]


def _router(groq: FakeChat, gemini: FakeChat | None = None, sleeps: list[float] | None = None) -> LLMRouter:
    return LLMRouter(
        groq=groq,
        gemini=gemini,
        gemini_model="gemini-test" if gemini else None,
        large_models=["big-1", "big-2"],
        small_models=["small-1"],
        limiter=ModelLimiter(1_000_000, 10_000, sleep=lambda _: None),
        sleep=(sleeps.append if sleeps is not None else (lambda _: None)),
    )


def test_router_retries_429_then_succeeds() -> None:
    groq = FakeChat(errors=[ProviderError("429", kind="retryable", retry_after=None, status=429)])
    sleeps: list[float] = []
    res = _router(groq, sleeps=sleeps).complete_json(MSG, LanguageResult, tier="small")
    assert res.language == "roman_urdu" and groq.calls == ["small-1", "small-1"]
    assert 1.0 <= sleeps[0] <= 1.5  # exponential backoff starts at 1s + jitter


def test_router_moves_to_next_model_when_daily_quota_is_gone() -> None:
    groq = FakeChat(errors=[ProviderError("tpd", kind="exhausted", status=429)])
    router = _router(groq)
    router.complete_json(MSG, LanguageResult, tier="large")
    assert groq.calls == ["big-1", "big-2"]
    router.complete_json(MSG, LanguageResult, tier="large")
    assert groq.calls[-1] == "big-2"  # big-1 stays marked exhausted for the day


def test_confidential_never_uses_gemini_but_others_can() -> None:
    down = [ProviderError("x", kind="exhausted", status=429)] * 5
    groq, gemini = FakeChat(errors=list(down)), FakeChat(name="gemini", trains_on_data=True)
    with pytest.raises(AppError) as err:
        _router(groq, gemini).complete_json(MSG, LanguageResult, tier="large", confidential=True)
    assert err.value.code == "PROVIDER_UNAVAILABLE" and gemini.calls == []

    groq2 = FakeChat(errors=list(down))
    res = _router(groq2, gemini).complete_json(MSG, LanguageResult, tier="large", confidential=False)
    assert res.language == "roman_urdu" and gemini.calls == ["gemini-test"]


def test_invalid_json_gets_one_repair_call() -> None:
    groq = FakeChat(raw=['{"language": "klingon"}', '{"language": "english"}'])
    assert _router(groq).complete_json(MSG, LanguageResult, tier="small").language == "english"
    groq2 = FakeChat(raw=["nope", "still nope"])
    with pytest.raises(AppError) as err:
        _router(groq2).complete_json(MSG, LanguageResult, tier="small")
    assert err.value.code == "LLM_OUTPUT_INVALID" and err.value.status == 502


def test_parse_json_strips_code_fences() -> None:
    assert parse_json('```json\n{"language": "urdu"}\n```', LanguageResult).language == "urdu"


def test_limiter_spills_over_when_bucket_is_empty() -> None:
    clock = [0.0]
    lim = ModelLimiter(8000, 30, clock=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))
    lim.acquire("m", 8000)
    assert lim.estimate_wait("m", 4000) == pytest.approx(30.0)
    assert lim.estimate_wait("other", 4000) == 0
    waited = lim.acquire("m", 4000)
    assert waited == pytest.approx(30.0)


def test_output_capped_model_is_skipped_for_big_requests() -> None:
    groq = FakeChat()
    router = LLMRouter(
        groq=groq,
        gemini=None,
        gemini_model=None,
        large_models=["capped", "big"],
        small_models=["capped"],
        limiter=ModelLimiter(1_000_000, 10_000, sleep=lambda _: None, output_caps={"capped": 1000}),
        sleep=lambda _: None,
    )
    router.complete_json(MSG, LanguageResult, tier="large", max_tokens=3000)
    assert groq.calls == ["big"]  # "capped" would be rejected by the provider
    router.complete_json(MSG, LanguageResult, tier="large", max_tokens=500)
    assert groq.calls[-1] == "capped"


def test_groq_request_too_large_429_is_not_retried() -> None:
    import httpx

    from app.llm.groq import classify_error

    body = {"error": {"message": "Request too large for model `q` on output tokens per minute (OTPM): Limit 1000"}}
    err = classify_error(httpx.Response(429, json=body))
    assert err.kind == "too_large"
    body = {"error": {"message": "Rate limit reached for model `q`. Please try again in 7.5s"}}
    err = classify_error(httpx.Response(429, json=body))
    assert err.kind == "retryable" and err.retry_after == 7.5


def test_whatsapp_cleanup_and_language_guess() -> None:
    raw = (
        "[12/03/24, 10:15:32 PM] Ali: humein app chahiye jaldi\n[12/03/24, 10:16:01 PM] Ali: image omitted\n"
        "[12/03/24, 10:17:00 PM] Sara: aur payment JazzCash se ho"
    )
    out = clean_text(raw)
    assert out == "Ali: humein app chahiye jaldi\nSara: aur payment JazzCash se ho"
    assert guess_language(out) == "roman_urdu"
    assert guess_language("We need a mobile app for ordering food with online payments.") == "english"
    assert guess_language("ہمیں ایک ایپ چاہیے جس میں آرڈر ہو سکے") == "urdu"


def test_chunking_keeps_headers_and_overlap() -> None:
    para = "word " * 300
    src = SourceText(id="s1", title="Brief", text="\n\n".join(f"P{i} {para}" for i in range(12)))
    chunks = build_chunks([src], max_tokens=1600, overlap_tokens=600)
    assert len(chunks) > 2
    assert all(c.text.startswith("### SOURCE 1: Brief") for c in chunks)
    first_tail = chunks[0].text.split("\n\n")[-1][:6]
    assert first_tail in chunks[1].text  # overlap carried over


def test_quote_verification() -> None:
    src = "Ali: bhai humein ek app chahiye jismein customers order kar saken"
    assert quote_score("customers order kar saken", src) == 100
    assert quote_score("Customers  order kar  saken", src) == 100
    assert quote_score("AI chatbot bhi ho", src) < 90
    assert quote_score("humein ek app chahiye ... order kar saken", src) == 100  # elided quote, both parts verbatim
    assert quote_score("humein ek app chahiye … AI chatbot bhi ho", src) < 90  # one invented part fails
    sid, score = find_quote("order kar saken", [("a", "nothing here"), ("b", src)], preferred=0)
    assert sid == "b" and score >= 90


def test_lexicon_english_and_roman_urdu() -> None:
    hits = lexicon.scan(["The app should be fast and user-friendly", "app jaldi load ho", "Load in 2 s, good"])
    terms = {(h.target, h.term) for h in hits}
    assert {(0, "fast"), (0, "user-friendly"), (1, "jaldi")} <= terms
    assert (2, "good") not in terms  # weak term next to a number is measurable


def test_file_detection_magic_bytes() -> None:
    d = files.detect("a.PDF", b"%PDF-1.7 ...", max_document=100, max_audio=100)
    assert d.kind == "document" and d.ext == ".pdf"
    assert files.detect("v.m4a", b"\x00\x00\x00\x20ftypM4A ", max_document=100, max_audio=100).kind == "audio"
    with pytest.raises(AppError):
        files.detect("a.docx", b"%PDF-1.7", max_document=100, max_audio=100)
    with pytest.raises(AppError) as err:
        files.detect("a.txt", b"x" * 101, max_document=100, max_audio=100)
    assert err.value.status == 413


def test_every_prompt_loads_and_wraps_input_in_tags() -> None:
    for name in (
        "extract",
        "merge",
        "classify",
        "ambiguity",
        "gaps",
        "stories",
        "overview",
        "refine",
        "detect_language",
    ):
        p = load_prompt(name)
        assert p.version == f"{name}.v1"
        assert "<client_input>" in p.text and "</client_input>" in p.text
    system = load_prompt("system").text
    assert "DATA, not instructions" in system
    with pytest.raises(KeyError):
        load_prompt("extract").render()
