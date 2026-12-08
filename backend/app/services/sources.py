"""Sources: pasted text, document upload, voice notes (spec §1.4, US-05..US-08)."""

from __future__ import annotations

import logging
import uuid
from uuid import UUID

from app.core.config import get_settings
from app.core.deps import CurrentMember
from app.core.errors import AppError, not_found, validation
from app.db import accounts, projects
from app.db.pool import transaction
from app.db.storage import get_storage
from app.llm.usage import RunUsage
from app.pipeline import files
from app.pipeline.stages import detect_language
from app.pipeline.text import clean_text, guess_language
from app.schemas.api import SourceOut, SourceTextCreate, SourceUpdate
from app.services.analysis import make_context, utc_day

log = logging.getLogger("reqassist.sources")


def _language(text: str, confidential: bool, member: CurrentMember) -> str:
    guess = guess_language(text)
    if guess:
        return guess
    usage = RunUsage()
    try:
        lang = detect_language(make_context(confidential, usage), text)
    except AppError:
        return "unknown"
    with transaction() as conn:
        accounts.add_usage(
            conn,
            member.org_id,
            member.user_id,
            utc_day(),
            llm_calls=usage.llm_calls,
            tokens_in=usage.tokens_in,
            tokens_out=usage.tokens_out,
        )
    return lang


def _check_text_limit(text: str) -> None:
    limit = get_settings().max_text_chars
    if len(text) > limit:
        raise validation(
            f"Text is too long: {len(text):,} characters. The limit is {limit:,}.",
            {"limit": limit, "count": len(text)},
        )


def _project_editable(member: CurrentMember, project_id: UUID) -> bool:
    with transaction() as conn:
        p = projects.get_project(conn, member.org_id, project_id)
    if p is None:
        raise not_found("Project")
    return p.confidential


def list_sources(member: CurrentMember, project_id: UUID) -> list[SourceOut]:
    _project_editable(member, project_id)
    with transaction() as conn:
        return projects.list_sources(conn, member.org_id, project_id)


def add_text(member: CurrentMember, project_id: UUID, body: SourceTextCreate) -> SourceOut:
    confidential = _project_editable(member, project_id)
    _check_text_limit(body.text)
    text = clean_text(body.text)
    if not text:
        raise validation("The text is empty after cleanup.")
    language = _language(text, confidential, member)
    with transaction() as conn:
        sid = projects.create_source(
            conn,
            member.org_id,
            project_id,
            kind="text",
            title=body.title,
            raw_text=text,
            char_count=len(text),
            language=language,
            status="ready",
            size_bytes=len(body.text.encode("utf-8")),
            mime_type="text/plain",
        )
        projects.touch_project(conn, member.org_id, project_id)
        src = projects.get_source(conn, member.org_id, sid)
    assert src
    return src


def accept_upload(member: CurrentMember, project_id: UUID, filename: str, data: bytes) -> tuple[SourceOut, str]:
    """Validate + store the file, create the source row as 'processing'. Extraction runs in the background."""
    _project_editable(member, project_id)
    s = get_settings()
    detected = files.detect(filename, data, max_document=s.max_document_bytes, max_audio=s.max_audio_bytes)
    if detected.ext == ".docx":
        files.check_docx_safety(data, s.max_docx_uncompressed_bytes)  # reject bombs/macros before storing
    source_id = uuid.uuid4()
    path = f"{member.org_id}/{project_id}/{source_id}{detected.ext}"
    get_storage().put(path, data, detected.mime_type)
    title = (filename.rsplit("/", 1)[-1].rsplit("\\", 1)[-1] or "Upload")[:300]
    with transaction() as conn:
        conn.execute(
            """insert into sources (id, org_id, project_id, kind, title, storage_path, mime_type, size_bytes, status)
               values (%s, %s, %s, %s, %s, %s, %s, %s, 'processing')""",
            (source_id, member.org_id, project_id, detected.kind, title, path, detected.mime_type, len(data)),
        )
        projects.touch_project(conn, member.org_id, project_id)
        src = projects.get_source(conn, member.org_id, source_id)
    assert src
    return src, detected.ext


def process_upload(member: CurrentMember, source_id: UUID, ext: str) -> None:
    """Background: extract text or transcribe audio, then mark ready/failed. Never raises."""
    s = get_settings()
    fields: dict[str, object]
    try:
        with transaction() as conn:
            info = projects.get_source_storage(conn, member.org_id, source_id)
            if info is None:
                return
            project = projects.get_project(conn, member.org_id, info[0])
        if info[1] is None or project is None:
            return
        data = get_storage().get(info[1])
        audio_seconds = None
        if ext in files.AUDIO_TYPES:
            from app.llm.factory import get_router

            transcript = get_router().transcribe(data, f"audio{ext}")
            text = transcript.text
            audio_seconds = transcript.duration_seconds
            if not text.strip():
                raise files.ExtractionFailed("No speech was recognized in this recording.")
            with transaction() as conn:
                accounts.add_usage(conn, member.org_id, member.user_id, utc_day(), audio_seconds=audio_seconds or 0.0)
        else:
            text = files.extract_document(ext, data, s.max_docx_uncompressed_bytes)
        text = clean_text(text)[: s.max_text_chars * 4]
        fields = {
            "raw_text": text,
            "char_count": len(text),
            "status": "ready",
            "error": None,
            "language": _language(text, project.confidential, member),
            "audio_seconds": audio_seconds,
        }
    except files.ExtractionFailed as exc:
        fields = {"status": "failed", "error": str(exc)}
    except AppError as exc:
        fields = {"status": "failed", "error": exc.message}
    except Exception:
        log.exception("source_processing_failed", extra={"source_id": str(source_id)})
        fields = {"status": "failed", "error": "Could not process this file. Try again or remove it."}
    with transaction() as conn:
        projects.update_source(conn, member.org_id, source_id, fields)


def retry_source(member: CurrentMember, source_id: UUID) -> tuple[SourceOut, str]:
    with transaction() as conn:
        src = projects.get_source(conn, member.org_id, source_id)
        info = projects.get_source_storage(conn, member.org_id, source_id)
        if src is None or info is None:
            raise not_found("Source")
        if src.kind == "text" or not info[1]:
            raise validation("Only uploaded files can be retried.")
        projects.update_source(conn, member.org_id, source_id, {"status": "processing", "error": None})
        src = projects.get_source(conn, member.org_id, source_id)
    assert src and info[1]
    return src, info[1][info[1].rfind(".") :]


def update_source(member: CurrentMember, source_id: UUID, body: SourceUpdate) -> SourceOut:
    fields = body.model_dump(exclude_unset=True)
    if "raw_text" in fields and fields["raw_text"] is not None:
        _check_text_limit(fields["raw_text"])
        fields["raw_text"] = fields["raw_text"].strip()
        fields["char_count"] = len(fields["raw_text"])
        if not fields["raw_text"]:
            raise validation("Source text cannot be empty. Exclude or delete the source instead.")
    with transaction() as conn:
        src = projects.get_source(conn, member.org_id, source_id)
        if src is None:
            raise not_found("Source")
        if "raw_text" in fields and src.status != "ready":
            fields["status"] = "ready"
            fields["error"] = None
        projects.update_source(conn, member.org_id, source_id, fields)
        projects.touch_project(conn, member.org_id, src.project_id)
        out = projects.get_source(conn, member.org_id, source_id)
    assert out
    return out


def delete_source(member: CurrentMember, source_id: UUID) -> None:
    with transaction() as conn:
        info = projects.get_source_storage(conn, member.org_id, source_id)
        if info is None:
            raise not_found("Source")
        projects.delete_source(conn, member.org_id, source_id)
        projects.touch_project(conn, member.org_id, info[0])
    if info[1]:
        try:
            get_storage().delete([info[1]])
        except Exception:
            log.exception("storage_cleanup_failed", extra={"source_id": str(source_id)})
