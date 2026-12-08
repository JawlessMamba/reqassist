"""Renderers: Markdown, Jira CSV, JSON, DOCX (python-docx), PDF (Jinja2 HTML -> WeasyPrint)."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.errors import AppError
from app.export.builder import PRIORITY_LABEL, SrsDocument, story_sentence
from app.schemas.api import SpecOut

TEMPLATES = Path(__file__).resolve().parent / "templates"
JIRA_PRIORITY = {"must": "Highest", "should": "High", "could": "Medium", "wont": "Low"}


def _md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


# ---------------------------------------------------------------- Markdown
def to_markdown(doc: SrsDocument) -> str:
    ov = doc.overview
    out: list[str] = [
        f"# Software Requirements Specification: {doc.project_name}",
        "",
        f"**Client:** {doc.client_name or '-'}  ",
        f"**Version:** {doc.version}  ",
        f"**Date:** {doc.date}  ",
        "*Prepared with ReqAssist*",
        "",
        "## 1. Introduction",
        "",
        "### 1.1 Purpose",
        f"This document specifies the software requirements for {doc.project_name}.",
        "",
        "### 1.2 Scope and overview",
        ov.summary or "-",
        "",
    ]
    if ov.goals:
        out += ["### 1.3 Goals", *[f"- {g}" for g in ov.goals], ""]
    out += ["## 2. Stakeholders and user roles", ""]
    out += [f"- {s}" for s in ov.stakeholders] or ["-"]
    out += ["", "| Role | Description |", "|---|---|"]
    out += [f"| {_md_escape(r.name)} | {_md_escape(r.description)} |" for r in ov.user_roles]
    out += ["", "## 3. Functional requirements", "", "| ID | Requirement | Priority | Status |", "|---|---|---|---|"]
    out += [
        f"| {r.code} | **{_md_escape(r.title)}**: {_md_escape(r.statement)}{' *(inferred)*' if r.inferred else ''} "
        f"| {PRIORITY_LABEL[r.priority]} | {r.review_status} |"
        for r in doc.functional
    ]
    out += ["", "## 4. Non-functional requirements", ""]
    for cat, items in doc.nfr_by_category:
        out += [f"### 4.x {cat.title()}", ""]
        for r in items:
            out.append(f"- **{r.code} {r.title}** ({PRIORITY_LABEL[r.priority]}): {r.statement}")
            out += [f"  - Given {c.given}, when {c.when}, then {c.then}." for c in r.acceptance_criteria]
        out.append("")
    out += ["## 5. Constraints and business rules", ""]
    out += [f"- **{r.code}** {r.statement}" for r in doc.constraints + doc.business_rules] or ["-"]
    out += ["", "## 6. User stories and acceptance criteria", ""]
    for req, stories in doc.stories_by_req:
        out += [f"### {req.code}: {req.title}", ""]
        for s in stories:
            out += [f"**{s.code}** ({PRIORITY_LABEL[s.priority]}): {story_sentence(s)}", ""]
            out += [f"- *Given* {c.given}, *when* {c.when}, *then* {c.then}." for c in s.acceptance_criteria]
            out.append("")
    out += ["## 7. Assumptions and out of scope", "", "### Assumptions"]
    out += [f"- {a}" for a in ov.assumptions] or ["-"]
    out += ["", "### Out of scope"]
    out += [f"- {a}" for a in ov.out_of_scope] or ["-"]
    out += ["", "## 8. Open questions", ""]
    out += [f"{i}. {q.question} *({q.priority})*" for i, q in enumerate(doc.open_questions, 1)] or ["None."]
    if doc.answered_questions:
        out += ["", "### Answered", ""]
        out += [f"- **Q:** {q.question}  \n  **A:** {q.answer}" for q in doc.answered_questions]
    out += ["", "## 9. Glossary", "", "| Term | Definition |", "|---|---|"]
    out += [f"| {_md_escape(g.term)} | {_md_escape(g.definition)} |" for g in ov.glossary]
    out += ["", "## Appendix: sources", ""]
    out += [f"- {s.title} ({s.kind}, {s.word_count} words)" for s in doc.sources] or ["-"]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- Jira CSV (US-18)
def to_jira_csv(doc: SrsDocument) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, quoting=csv.QUOTE_ALL, lineterminator="\r\n")
    w.writerow(["Summary", "Description", "Issue Type", "Priority", "Labels", "Acceptance Criteria"])
    for req, stories in doc.stories_by_req:
        for s in stories:
            summary = f"{s.code}: As a {s.role}, I want {s.goal}"[:250]
            description = f"{story_sentence(s)}\n\nRequirement {req.code}: {req.statement}"
            criteria = "\n".join(f"Given {c.given}, when {c.when}, then {c.then}." for c in s.acceptance_criteria)
            labels = " ".join(x.replace(" ", "_") for x in [req.code, req.nfr_category or ""] if x)
            w.writerow([summary, description, "Story", JIRA_PRIORITY[s.priority], labels, criteria])
    return "\ufeff" + buf.getvalue()  # BOM so Excel/Jira read Urdu text correctly


# ---------------------------------------------------------------- JSON
def to_json(spec: SpecOut, include_rejected: bool) -> str:
    data = spec.model_dump(mode="json")
    if not include_rejected:
        data["requirements"] = [r for r in data["requirements"] if r["review_status"] != "rejected"]
        kept = {r["id"] for r in data["requirements"]}
        data["stories"] = [
            s for s in data["stories"] if s["review_status"] != "rejected" and s["requirement_id"] in kept
        ]
    return json.dumps(data, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- HTML / PDF
_env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))


def to_html(doc: SrsDocument) -> str:
    return _env.get_template("srs.html.j2").render(doc=doc, P=PRIORITY_LABEL, story_sentence=story_sentence)


def to_pdf(doc: SrsDocument) -> bytes:
    try:
        from weasyprint import HTML
    except (ImportError, OSError) as exc:  # system libraries (Pango) missing, e.g. native Windows
        raise AppError(
            "EXPORT_UNAVAILABLE",
            "PDF export needs the server's PDF libraries. Use DOCX or Markdown, or run the backend in Docker.",
            503,
        ) from exc
    return bytes(HTML(string=to_html(doc)).write_pdf())


# ---------------------------------------------------------------- DOCX
def to_docx(doc: SrsDocument) -> bytes:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    d = Document()
    style = d.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    def heading(text: str, level: int) -> None:
        h = d.add_heading(text, level=level)
        for run in h.runs:
            run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)

    def bullets(items: list[str]) -> None:
        if not items:
            d.add_paragraph("-")
        for item in items:
            d.add_paragraph(item, style="List Bullet")

    def table(headers: list[str], rows: list[list[str]]) -> None:
        t = d.add_table(rows=1, cols=len(headers))
        t.style = "Light Grid Accent 1"
        for i, h in enumerate(headers):
            t.rows[0].cells[i].text = h
        for row in rows:
            cells = t.add_row().cells
            for i, value in enumerate(row):
                cells[i].text = value
        d.add_paragraph()

    # cover
    for _ in range(6):
        d.add_paragraph()
    title = d.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = title.add_run("Software Requirements Specification")
    r.bold = True
    r.font.size = Pt(24)
    sub = d.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub.add_run(doc.project_name).font.size = Pt(18)
    meta = d.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta.add_run(f"Client: {doc.client_name or '-'}\nVersion: {doc.version}\nDate: {doc.date}\nPrepared with ReqAssist")
    d.add_page_break()  # type: ignore[no-untyped-call]

    # table of contents field (Word fills it on open / F9)
    heading("Contents", 1)
    p = d.add_paragraph()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), 'TOC \\o "1-2" \\h \\z \\u')
    p._p.append(fld)
    d.add_paragraph().add_run("Right-click and choose Update Field to refresh the table of contents.").italic = True
    d.add_page_break()  # type: ignore[no-untyped-call]

    ov = doc.overview
    heading("1. Introduction", 1)
    heading("1.1 Purpose", 2)
    d.add_paragraph(f"This document specifies the software requirements for {doc.project_name}.")
    heading("1.2 Scope and overview", 2)
    d.add_paragraph(ov.summary or "-")
    if ov.goals:
        heading("1.3 Goals", 2)
        bullets(ov.goals)
    heading("2. Stakeholders and user roles", 1)
    bullets(ov.stakeholders)
    if ov.user_roles:
        table(["Role", "Description"], [[u.name, u.description] for u in ov.user_roles])
    heading("3. Functional requirements", 1)
    table(
        ["ID", "Requirement", "Priority"],
        [
            [x.code, f"{x.title}: {x.statement}" + (" (inferred)" if x.inferred else ""), PRIORITY_LABEL[x.priority]]
            for x in doc.functional
        ],
    )
    heading("4. Non-functional requirements", 1)
    for cat, items in doc.nfr_by_category:
        heading(cat.title(), 2)
        for x in items:
            d.add_paragraph(f"{x.code} {x.title} ({PRIORITY_LABEL[x.priority]}): {x.statement}")
            for c in x.acceptance_criteria:
                d.add_paragraph(f"Given {c.given}, when {c.when}, then {c.then}.", style="List Bullet")
    heading("5. Constraints and business rules", 1)
    bullets([f"{x.code} {x.statement}" for x in doc.constraints + doc.business_rules])
    heading("6. User stories and acceptance criteria", 1)
    for req, stories in doc.stories_by_req:
        heading(f"{req.code}: {req.title}", 2)
        for s in stories:
            para = d.add_paragraph()
            para.add_run(f"{s.code} ").bold = True
            para.add_run(f"({PRIORITY_LABEL[s.priority]}) {story_sentence(s)}")
            for c in s.acceptance_criteria:
                d.add_paragraph(f"Given {c.given}, when {c.when}, then {c.then}.", style="List Bullet")
    heading("7. Assumptions and out of scope", 1)
    heading("Assumptions", 2)
    bullets(ov.assumptions)
    heading("Out of scope", 2)
    bullets(ov.out_of_scope)
    heading("8. Open questions", 1)
    bullets([f"{q.question} ({q.priority})" for q in doc.open_questions] or ["None."])
    heading("9. Glossary", 1)
    if ov.glossary:
        table(["Term", "Definition"], [[g.term, g.definition] for g in ov.glossary])
    else:
        d.add_paragraph("-")
    heading("Appendix: sources", 1)
    bullets([f"{s.title} ({s.kind}, {s.word_count} words)" for s in doc.sources])

    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()
