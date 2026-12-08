"""Sources: pasted text (US-05), uploads with abuse checks (US-06, §6.1 DoS), voice notes (US-07)."""

from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from tests.conftest import User
from tests.fakes import BRIEF


def _project(client: TestClient, user: User) -> str:
    return str(client.post("/api/v1/projects", json={"name": "P"}, headers=user.headers).json()["id"])


def _docx(extra: dict[str, bytes] | None = None, body: str = "Client wants a login page.") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        z.writestr(
            "_rels/.rels",
            '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        )
        z.writestr(
            "word/document.xml",
            f'<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>{body}</w:t></w:r></w:p><w:tbl><w:tr><w:tc><w:p><w:r><w:t>Cell A</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>Cell B</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>',
        )
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return buf.getvalue()


def test_paste_text_cleans_whatsapp_and_detects_language(client: TestClient, user: User) -> None:
    pid = _project(client, user)
    r = client.post(
        f"/api/v1/projects/{pid}/sources/text", json={"title": "WhatsApp", "text": BRIEF}, headers=user.headers
    )
    assert r.status_code == 201, r.text
    s = r.json()
    assert "10:15 pm" not in s["raw_text"] and "Media omitted" not in s["raw_text"]
    assert s["raw_text"].startswith("Ali: bhai humein")  # speaker names kept
    assert s["language"] == "roman_urdu" and s["status"] == "ready" and s["word_count"] > 10


def test_text_over_limit_reports_count(client: TestClient, user: User) -> None:
    pid = _project(client, user)
    r = client.post(
        f"/api/v1/projects/{pid}/sources/text", json={"title": "big", "text": "a" * 50_001}, headers=user.headers
    )
    assert r.status_code == 422
    assert r.json()["error"]["details"] == {"limit": 50_000, "count": 50_001}


def test_upload_txt_and_docx_extract_text(client: TestClient, user: User) -> None:
    pid = _project(client, user)
    r = client.post(
        f"/api/v1/projects/{pid}/sources/upload",
        headers=user.headers,
        files={"file": ("brief.txt", b"The client needs an admin panel to manage orders.", "text/plain")},
    )
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "processing"
    r = client.post(
        f"/api/v1/projects/{pid}/sources/upload",
        headers=user.headers,
        files={"file": ("brief.docx", _docx(), "application/octet-stream")},
    )
    assert r.status_code == 201, r.text
    sources = client.get(f"/api/v1/projects/{pid}/sources", headers=user.headers).json()
    assert [s["status"] for s in sources] == ["ready", "ready"]
    assert "Cell A | Cell B" in sources[1]["raw_text"]


def test_scanned_pdf_is_marked_failed(client: TestClient, user: User) -> None:
    pid = _project(client, user)
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(612, 792)  # an image-only scan has no extractable text, like a blank page
    buf = io.BytesIO()
    writer.write(buf)
    pdf = buf.getvalue()
    r = client.post(
        f"/api/v1/projects/{pid}/sources/upload",
        headers=user.headers,
        files={"file": ("scan.pdf", pdf, "application/pdf")},
    )
    assert r.status_code == 201
    src = client.get(f"/api/v1/projects/{pid}/sources", headers=user.headers).json()[0]
    assert src["status"] == "failed"
    assert src["error"] == "This looks like a scanned PDF; text-based files only for now."


def test_upload_abuse_is_rejected(client: TestClient, user: User) -> None:
    pid = _project(client, user)
    url = f"/api/v1/projects/{pid}/sources/upload"
    # wrong extension
    r = client.post(url, headers=user.headers, files={"file": ("x.exe", b"MZ....", "application/octet-stream")})
    assert r.status_code == 415 and r.json()["error"]["code"] == "UNSUPPORTED_FILE"
    # extension does not match magic bytes
    r = client.post(url, headers=user.headers, files={"file": ("x.pdf", b"not a pdf at all", "application/pdf")})
    assert r.status_code == 415
    # oversize document (> 10 MB)
    r = client.post(url, headers=user.headers, files={"file": ("big.txt", b"a" * (10 * 1024 * 1024 + 1), "text/plain")})
    assert r.status_code == 413 and r.json()["error"]["code"] == "FILE_TOO_LARGE"
    # zip bomb DOCX (expands past 50 MB)
    bomb = _docx({"word/media/bomb.xml": b"0" * (51 * 1024 * 1024)})
    r = client.post(url, headers=user.headers, files={"file": ("bomb.docx", bomb, "application/octet-stream")})
    assert r.status_code == 413
    # macro-enabled
    macro = _docx({"word/vbaProject.bin": b"macro"})
    r = client.post(url, headers=user.headers, files={"file": ("m.docx", macro, "application/octet-stream")})
    assert r.status_code == 415
    assert client.get(f"/api/v1/projects/{pid}/sources", headers=user.headers).json() == []


def test_voice_note_is_transcribed_and_editable(client: TestClient, user: User) -> None:
    pid = _project(client, user)
    r = client.post(
        f"/api/v1/projects/{pid}/sources/upload",
        headers=user.headers,
        files={"file": ("note.ogg", b"OggS" + b"\x00" * 200, "audio/ogg")},
    )
    assert r.status_code == 201, r.text
    src = client.get(f"/api/v1/projects/{pid}/sources", headers=user.headers).json()[0]
    assert src["kind"] == "audio" and src["status"] == "ready"
    assert "Android" in src["raw_text"] and src["audio_seconds"] == 4.2
    r = client.patch(
        f"/api/v1/sources/{src['id']}",
        json={"raw_text": "Android aur iPhone dono", "included": False},
        headers=user.headers,
    )
    assert r.json()["raw_text"] == "Android aur iPhone dono" and r.json()["included"] is False
