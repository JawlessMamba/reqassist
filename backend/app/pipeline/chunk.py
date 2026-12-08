"""Chunking (spec §5.3 step 2): concatenate included sources with headers, split on paragraph
boundaries into ~2,500-token chunks with ~200 tokens of overlap."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.llm.base import estimate_tokens


@dataclass(frozen=True)
class SourceText:
    id: str
    title: str
    text: str


@dataclass
class Chunk:
    text: str
    source_indexes: list[int] = field(default_factory=list)  # 1-based, matches "### SOURCE n"


def _paragraphs(source_no: int, src: SourceText) -> list[tuple[int, str]]:
    paras = [p.strip() for p in src.text.split("\n\n") if p.strip()]
    out: list[tuple[int, str]] = []
    for p in paras:
        # very long single paragraphs (WhatsApp exports have few blank lines) -> split on lines
        if estimate_tokens(p) > 800:
            buf: list[str] = []
            for line in p.splitlines():
                buf.append(line)
                if estimate_tokens("\n".join(buf)) > 600:
                    out.append((source_no, "\n".join(buf)))
                    buf = []
            if buf:
                out.append((source_no, "\n".join(buf)))
        else:
            out.append((source_no, p))
    return out


def build_chunks(sources: list[SourceText], max_tokens: int = 2500, overlap_tokens: int = 200) -> list[Chunk]:
    units: list[tuple[int, str]] = []
    for n, src in enumerate(sources, start=1):
        units.extend(_paragraphs(n, src))

    chunks: list[Chunk] = []
    current: list[tuple[int, str]] = []

    def render(items: list[tuple[int, str]]) -> Chunk:
        lines: list[str] = []
        last_src = None
        idx: list[int] = []
        for src_no, para in items:
            if src_no != last_src:
                lines.append(f"### SOURCE {src_no}: {sources[src_no - 1].title}")
                last_src = src_no
                idx.append(src_no)
            lines.append(para)
        return Chunk(text="\n\n".join(lines), source_indexes=idx)

    def size(items: list[tuple[int, str]]) -> int:
        return sum(estimate_tokens(p) + 2 for _, p in items) + 12 * len({s for s, _ in items})

    for unit in units:
        if current and size([*current, unit]) > max_tokens:
            chunks.append(render(current))
            # carry the tail of the previous chunk as overlap
            tail: list[tuple[int, str]] = []
            for item in reversed(current):
                if size([item, *tail]) > overlap_tokens:
                    break
                tail.insert(0, item)
            current = tail
        current.append(unit)
    if current:
        chunks.append(render(current))
    return chunks
