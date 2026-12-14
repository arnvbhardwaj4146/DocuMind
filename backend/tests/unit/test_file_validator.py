"""Unit tests for file validation, header verification, and filename sanitization."""

import io
import zipfile

import pytest

from backend.core.config import FIXED_MAX_UPLOAD_BYTES
from backend.core.exceptions import (
    CorruptedFileError,
    EmptyFileError,
    FileTooLargeError,
    UnsupportedFileTypeError,
)
from backend.services.file_validator import sanitize_display_name, validate_upload


def _build_minimal_docx_bytes() -> bytes:
    """Create minimal valid DOCX zip bytes containing word/document.xml."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("word/document.xml", "<w:document/>")
    return buf.getvalue()


def test_validate_upload_accepts_all_supported_formats() -> None:
    """Verify PDF, DOCX, TXT, and MD payloads pass validation with UUID keys."""
    pdf = validate_upload("notes.PDF", b"%PDF-1.4\n1 0 obj\n", FIXED_MAX_UPLOAD_BYTES)
    assert pdf.file_type == "pdf"
    assert pdf.stored_filename == f"{pdf.document_id}.pdf"

    docx = validate_upload("report.docx", _build_minimal_docx_bytes(), FIXED_MAX_UPLOAD_BYTES)
    assert docx.file_type == "docx"

    txt = validate_upload("readme.txt", "Hello world".encode("utf-8-sig"), FIXED_MAX_UPLOAD_BYTES)
    assert txt.file_type == "txt"

    md = validate_upload("study.md", b"# Heading\nBody", FIXED_MAX_UPLOAD_BYTES)
    assert md.file_type == "md"


def test_validate_upload_enforces_exact_10mb_boundary() -> None:
    """Verify 10,485,760 bytes is accepted while 10,485,761 bytes is rejected."""
    exact = validate_upload("big.txt", b"a" * FIXED_MAX_UPLOAD_BYTES, FIXED_MAX_UPLOAD_BYTES)
    assert exact.file_size_bytes == FIXED_MAX_UPLOAD_BYTES

    with pytest.raises(FileTooLargeError) as exc:
        validate_upload("too_big.txt", b"a" * (FIXED_MAX_UPLOAD_BYTES + 1), FIXED_MAX_UPLOAD_BYTES)
    assert exc.value.status_code == 413


def test_validate_upload_rejects_empty_and_unsupported_files() -> None:
    """Verify 0-byte files, unknown extensions, and spoofed headers are rejected."""
    with pytest.raises(EmptyFileError):
        validate_upload("empty.txt", b"", FIXED_MAX_UPLOAD_BYTES)

    with pytest.raises(UnsupportedFileTypeError) as ext_exc:
        validate_upload("image.png", b"\x89PNG\r\n\x1a\n", FIXED_MAX_UPLOAD_BYTES)
    assert ext_exc.value.status_code == 415

    with pytest.raises(UnsupportedFileTypeError):
        validate_upload("fake.pdf", b"not a real pdf", FIXED_MAX_UPLOAD_BYTES)

    with pytest.raises(UnsupportedFileTypeError):
        validate_upload("fake.docx", b"not a zip", FIXED_MAX_UPLOAD_BYTES)

    bad_zip = io.BytesIO()
    with zipfile.ZipFile(bad_zip, "w") as archive:
        archive.writestr("other.xml", "<root/>")
    with pytest.raises(UnsupportedFileTypeError):
        validate_upload("wrong_zip.docx", bad_zip.getvalue(), FIXED_MAX_UPLOAD_BYTES)

    with pytest.raises(UnsupportedFileTypeError):
        validate_upload("binary.txt", b"hello\x00world", FIXED_MAX_UPLOAD_BYTES)


def test_validate_upload_rejects_corrupted_zip_and_invalid_utf8() -> None:
    """Verify broken DOCX zip, zip-bomb sizes, and invalid UTF-8 raise errors."""
    with pytest.raises(CorruptedFileError):
        validate_upload("broken.docx", b"PK\x03\x04corrupted-zip", FIXED_MAX_UPLOAD_BYTES)

    with pytest.raises(CorruptedFileError):
        validate_upload("bad.md", b"\xff\xfe\xfd", FIXED_MAX_UPLOAD_BYTES)


def test_validate_upload_rejects_docx_zip_bomb(monkeypatch) -> None:
    """Verify DOCX archives declaring excessive uncompressed bytes are rejected."""
    buf = _build_minimal_docx_bytes()

    class _HugeInfo:
        filename = "word/document.xml"
        file_size = 60 * 1024 * 1024

    monkeypatch.setattr(zipfile.ZipFile, "infolist", lambda self: [_HugeInfo()])
    with pytest.raises(UnsupportedFileTypeError, match="uncompressed size"):
        validate_upload("bomb.docx", buf, FIXED_MAX_UPLOAD_BYTES)


def test_sanitize_display_name_strips_traversal_and_control_chars() -> None:
    """Verify directory traversal, control chars, and long names are sanitized."""
    assert sanitize_display_name("../../secret\\evil\x00.pdf", "pdf") == "evil.pdf"
    assert sanitize_display_name(".../", "txt") == "untitled.txt"
    long_name = sanitize_display_name("a" * 300 + ".md", "md")
    assert len(long_name) <= 255
    assert long_name.endswith(".md")
