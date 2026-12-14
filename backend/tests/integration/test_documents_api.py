"""Integration tests for US1 upload, library sort/filter, detail, and deletion APIs."""

import io
import sqlite3
from pathlib import Path

from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from pypdf import PdfWriter

from backend.core.config import FIXED_MAX_UPLOAD_BYTES, Settings
from backend.main import create_app


def _make_docx_bytes(text: str) -> bytes:
    """Create DOCX bytes containing one paragraph."""
    buf = io.BytesIO()
    doc = DocxDocument()
    doc.add_paragraph(text)
    doc.save(buf)
    return buf.getvalue()


def _make_blank_pdf_bytes() -> bytes:
    """Create valid blank PDF bytes with zero extractable text."""
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(buf)
    return buf.getvalue()


def _make_encrypted_pdf_bytes() -> bytes:
    """Create password-protected PDF bytes."""
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("pass")
    writer.write(buf)
    return buf.getvalue()


def test_upload_all_formats_and_works_without_ai_key(tmp_path: Path) -> None:
    """Verify uploads succeed with empty AI_API_KEY and return has_summary=false."""
    settings = Settings(
        ai_api_key="",
        database_path=tmp_path / "documind.db",
        upload_dir=tmp_path / "uploads",
    )
    with TestClient(create_app(settings)) as test_client:
        resp_txt = test_client.post(
            "/api/documents",
            files={"file": ("alpha.txt", b"Alpha content", "text/plain")},
        )
        assert resp_txt.status_code == 201
        txt_data = resp_txt.json()
        assert txt_data["status"] == "ready"
        assert txt_data["has_summary"] is False

        resp_md = test_client.post(
            "/api/documents",
            files={"file": ("beta.md", b"# Beta\nMarkdown text", "text/markdown")},
        )
        assert resp_md.status_code == 201
        assert resp_md.json()["has_summary"] is False

        resp_docx = test_client.post(
            "/api/documents",
            files={
                "file": (
                    "gamma.docx",
                    _make_docx_bytes("Word document text"),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert resp_docx.status_code == 201
        assert resp_docx.json()["status"] == "ready"

        list_resp = test_client.get("/api/documents")
        assert list_resp.status_code == 200
        assert list_resp.json()["total"] == 3


def test_rejected_uploads_leave_no_db_records_or_disk_files(
    client: TestClient,
    test_settings: Settings,
) -> None:
    """Verify 413, 415, and 400 CORRUPTED_FILE rejections persist zero DB or disk state."""
    oversized = client.post(
        "/api/documents",
        files={"file": ("huge.txt", b"x" * (FIXED_MAX_UPLOAD_BYTES + 1), "text/plain")},
    )
    assert oversized.status_code == 413
    assert oversized.json()["error_code"] == "FILE_TOO_LARGE"

    unsupported = client.post(
        "/api/documents",
        files={"file": ("bad.png", b"\x89PNG\r\n", "image/png")},
    )
    assert unsupported.status_code == 415
    assert unsupported.json()["error_code"] == "UNSUPPORTED_FILE_TYPE"

    encrypted = client.post(
        "/api/documents",
        files={"file": ("locked.pdf", _make_encrypted_pdf_bytes(), "application/pdf")},
    )
    assert encrypted.status_code == 400
    assert encrypted.json()["error_code"] == "CORRUPTED_FILE"

    list_resp = client.get("/api/documents")
    assert list_resp.json()["total"] == 0
    assert list(test_settings.upload_dir.iterdir()) == []


def test_empty_document_sort_filter_detail_and_cascade_delete(
    client: TestClient,
    test_settings: Settings,
) -> None:
    """Verify empty doc handling, sorting/filtering, detail lookup, and cascade deletion."""
    ready_resp = client.post(
        "/api/documents",
        files={"file": ("zeta-notes.md", b"# Zeta\nSome readable content.", "text/markdown")},
    )
    assert ready_resp.status_code == 201
    ready_id = ready_resp.json()["id"]

    empty_resp = client.post(
        "/api/documents",
        files={"file": ("alpha-blank.pdf", _make_blank_pdf_bytes(), "application/pdf")},
    )
    assert empty_resp.status_code == 201
    assert empty_resp.json()["status"] == "empty"
    empty_id = empty_resp.json()["id"]

    sorted_asc = client.get("/api/documents", params={"sort_by": "name", "sort_order": "asc"})
    names = [item["display_name"] for item in sorted_asc.json()["items"]]
    assert names == ["alpha-blank.pdf", "zeta-notes.md"]

    filtered_type = client.get("/api/documents", params={"file_type": "md"})
    assert filtered_type.json()["total"] == 1
    assert filtered_type.json()["items"][0]["id"] == ready_id

    filtered_status = client.get("/api/documents", params={"status": "empty"})
    assert filtered_status.json()["total"] == 1
    assert filtered_status.json()["items"][0]["id"] == empty_id

    detail_resp = client.get(f"/api/documents/{ready_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["summary"] is None

    del_resp = client.delete(f"/api/documents/{ready_id}")
    assert del_resp.status_code == 200
    assert del_resp.json() == {"deleted": True, "id": ready_id}

    assert client.get(f"/api/documents/{ready_id}").status_code == 404
    remaining_files = list(test_settings.upload_dir.iterdir())
    assert len(remaining_files) == 1  # only empty_id remains on disk

    conn = sqlite3.connect(str(test_settings.database_path))
    try:
        chunk_count = conn.execute(
            "SELECT COUNT(*) FROM document_chunks WHERE document_id = ?", (ready_id,)
        ).fetchone()[0]
        fts_count = conn.execute(
            "SELECT COUNT(*) FROM chunks_fts WHERE document_id = ?", (ready_id,)
        ).fetchone()[0]
        assert chunk_count == 0
        assert fts_count == 0
    finally:
        conn.close()
