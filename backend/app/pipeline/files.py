"""Upload validation and text extraction (spec §5.3 Ingest, §6.2 Uploads).

Checks extension AND magic bytes, size caps, DOCX uncompressed-size cap (zip bombs), and rejects
macro-enabled or object-embedding documents. Uploaded files are never executed or rendered.
"""

from __future__ import annotations

import io
import zipfile
from dataclasses import dataclass
from typing import Literal

from app.core.errors import AppError

Kind = Literal["document", "audio"]

DOC_TYPES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}
AUDIO_TYPES: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".webm": "audio/webm",
}
MIN_CHARS_PER_PAGE = 50
SCANNED_PDF_MESSAGE = "This looks like a scanned PDF; text-based files only for now."


@dataclass(frozen=True)
class DetectedFile:
    kind: Kind
    ext: str
    mime_type: str


def unsupported(
    message: str = "Unsupported file type. Use PDF, DOCX, TXT or a voice note (MP3, M4A, WAV, OGG, WEBM).",
) -> AppError:
    return AppError("UNSUPPORTED_FILE", message, 415)


def _ext(filename: str) -> str:
    name = filename.lower().strip()
    return name[name.rfind(".") :] if "." in name else ""


def _magic_ok(ext: str, head: bytes) -> bool:
    if ext == ".pdf":
        return head[:1024].lstrip().startswith(b"%PDF-")
    if ext == ".docx":
        return head.startswith(b"PK\x03\x04")
    if ext == ".txt":
        return b"\x00" not in head[:4096] or head.startswith((b"\xff\xfe", b"\xfe\xff"))
    if ext == ".mp3":
        return head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    if ext == ".m4a":
        return head[4:8] == b"ftyp"
    if ext == ".wav":
        return head.startswith(b"RIFF") and head[8:12] == b"WAVE"
    if ext in (".ogg", ".opus"):
        return head.startswith(b"OggS")
    if ext == ".webm":
        return head.startswith(b"\x1a\x45\xdf\xa3")
    return False


def detect(filename: str, data: bytes, *, max_document: int, max_audio: int) -> DetectedFile:
    ext = _ext(filename)
    if ext in DOC_TYPES:
        kind: Kind = "document"
        mime = DOC_TYPES[ext]
        limit = max_document
    elif ext in AUDIO_TYPES:
        kind = "audio"
        mime = AUDIO_TYPES[ext]
        limit = max_audio
    else:
        raise unsupported()
    if len(data) > limit:
        raise AppError(
            "FILE_TOO_LARGE",
            f"File is too large. The limit is {limit // (1024 * 1024)} MB for this type.",
            413,
            {"limit_bytes": limit, "size_bytes": len(data)},
        )
    if not data:
        raise AppError("VALIDATION_ERROR", "The file is empty.", 422)
    if not _magic_ok(ext, data[:4096]):
        raise unsupported("The file content does not match its extension.")
    return DetectedFile(kind=kind, ext=ext, mime_type=mime)


# ---------------------------------------------------------------- extraction
class ExtractionFailed(Exception):
    """Shown on the source card (status=failed, error=message)."""


def extract_pdf(data: bytes) -> str:
    pages: list[str] = []
    try:
        import pdfplumber

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if len(pdf.pages) > 500:
                raise ExtractionFailed("PDF has too many pages (max 500).")
            for page in pdf.pages:
                pages.append(page.extract_text() or "")
    except ExtractionFailed:
        raise
    except Exception:
        pages = []
    if not any(p.strip() for p in pages):
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise ExtractionFailed("This PDF is password-protected. Remove the password and upload again.")
            pages = [(p.extract_text() or "") for p in reader.pages[:500]]
        except ExtractionFailed:
            raise
        except Exception as exc:
            raise ExtractionFailed("Could not read this PDF. It may be damaged.") from exc
    text = "\n\n".join(p.strip() for p in pages if p.strip())
    if len(text.strip()) < MIN_CHARS_PER_PAGE * max(1, len(pages)):
        raise ExtractionFailed(SCANNED_PDF_MESSAGE)
    return text


def check_docx_safety(data: bytes, max_uncompressed: int) -> None:
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise unsupported("This DOCX file is damaged.") from exc
    with zf:
        names = zf.namelist()
        if "[Content_Types].xml" not in names or not any(n.startswith("word/") for n in names):
            raise unsupported("This is not a Word (DOCX) document.")
        total = 0
        for info in zf.infolist():
            total += info.file_size
            if total > max_uncompressed:
                raise AppError("FILE_TOO_LARGE", "This DOCX expands to more than 50 MB and was rejected.", 413)
            # zip-bomb heuristic: absurd compression ratio on a single member
            if info.compress_size and info.file_size / info.compress_size > 200 and info.file_size > 5_000_000:
                raise AppError("FILE_TOO_LARGE", "This DOCX looks like a compression bomb and was rejected.", 413)
        lowered = [n.lower() for n in names]
        if any(n.endswith("vbaproject.bin") for n in lowered):
            raise unsupported("Macro-enabled documents are not accepted.")
        if any("/embeddings/" in n or "/activex/" in n or n.endswith(".bin") for n in lowered):
            raise unsupported("Documents with embedded objects are not accepted.")


def extract_docx(data: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(data))
    parts: list[str] = []
    body = document.element.body
    # Walk paragraphs and tables in document order.
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            text = "".join(t.text or "" for t in child.iter() if t.tag.endswith("}t"))
            if text.strip():
                parts.append(text)
        elif tag == "tbl":
            for row in child.iter():
                if not row.tag.endswith("}tr"):
                    continue
                cells = []
                for cell in row.iter():
                    if cell.tag.endswith("}tc"):
                        cells.append(" ".join(t.text or "" for t in cell.iter() if t.tag.endswith("}t")).strip())
                if any(cells):
                    parts.append(" | ".join(cells))
    text = "\n".join(parts)
    if not text.strip():
        raise ExtractionFailed("This document has no readable text.")
    return text


def extract_txt(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-16", "cp1252"):
        try:
            text = data.decode(enc)
            if enc == "utf-16" and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
                continue
            return text
        except UnicodeDecodeError:
            continue
    raise ExtractionFailed("Could not decode this text file. Save it as UTF-8 and try again.")


def extract_document(ext: str, data: bytes, max_docx_uncompressed: int) -> str:
    if ext == ".pdf":
        return extract_pdf(data)
    if ext == ".docx":
        check_docx_safety(data, max_docx_uncompressed)
        return extract_docx(data)
    if ext == ".txt":
        return extract_txt(data)
    raise unsupported()
