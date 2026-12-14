"""Unit tests for PDF, DOCX, TXT, and MD text extraction."""

from pathlib import Path

import pytest
from docx import Document as DocxDocument
from pypdf import PdfWriter

from backend.core.exceptions import CorruptedFileError
from backend.services.text_extractor import extract_text

# Minimal single-page PDF stream containing readable Helvetica text
_READABLE_PDF_BYTES = (
    b"%PDF-1.4\n"
    b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
    b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
    b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
    b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
    b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
    b"5 0 obj << /Length 44 >> stream\n"
    b"BT /F1 12 Tf 72 720 Td (DocuMind PDF Text) Tj ET\n"
    b"endstream endobj\n"
    b"xref\n0 6\n"
    b"0000000000 65535 f \n"
    b"0000000009 00000 n \n"
    b"0000000058 00000 n \n"
    b"0000000115 00000 n \n"
    b"0000000241 00000 n \n"
    b"0000000309 00000 n \n"
    b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n404\n%%EOF\n"
)


def test_extract_pdf_text_and_blank_pdf(tmp_path: Path) -> None:
    """Verify PDF extraction preserves page numbers and blank PDFs return zero chars."""
    pdf_path = tmp_path / "sample.pdf"
    pdf_path.write_bytes(_READABLE_PDF_BYTES)
    result = extract_text(pdf_path, "pdf")
    assert result.page_count == 1
    assert result.char_count > 0
    assert result.segments[0].page_number == 1
    assert "DocuMind PDF Text" in result.segments[0].text

    blank_path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    with blank_path.open("wb") as handle:
        writer.write(handle)
    blank_result = extract_text(blank_path, "pdf")
    assert blank_result.page_count == 1
    assert blank_result.char_count == 0
    assert blank_result.segments == []


def test_extract_encrypted_and_corrupted_pdf_raises(tmp_path: Path) -> None:
    """Verify password-protected and corrupted PDFs raise CorruptedFileError."""
    enc_path = tmp_path / "encrypted.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret")
    with enc_path.open("wb") as handle:
        writer.write(handle)

    with pytest.raises(CorruptedFileError, match="Password-protected"):
        extract_text(enc_path, "pdf")

    corrupt_path = tmp_path / "corrupt.pdf"
    corrupt_path.write_bytes(b"%PDF-1.4\n%%corrupted")
    with pytest.raises(CorruptedFileError):
        extract_text(corrupt_path, "pdf")


def test_extract_docx_paragraphs_and_tables(tmp_path: Path) -> None:
    """Verify DOCX extraction captures heading sections, paragraphs, and table cells."""
    docx_path = tmp_path / "notes.docx"
    doc = DocxDocument()
    doc.add_heading("Introduction", level=1)
    doc.add_paragraph("DocuMind processes Word documents cleanly.")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    doc.save(str(docx_path))

    result = extract_text(docx_path, "docx")
    assert result.page_count is None
    assert result.char_count > 0
    assert result.segments[0].section_label == "Introduction"
    assert "DocuMind processes Word documents cleanly." in result.segments[0].text
    assert "Metric | Value" in result.segments[0].text


def test_extract_txt_and_markdown_sections(tmp_path: Path) -> None:
    """Verify TXT and Markdown extraction preserve headings and handle whitespace-only."""
    md_path = tmp_path / "guide.md"
    md_path.write_text("# Overview\nFirst paragraph.\n\n## Details\nSecond paragraph.", "utf-8")
    md_result = extract_text(md_path, "md")
    assert len(md_result.segments) == 2
    assert md_result.segments[0].section_label == "Overview"
    assert md_result.segments[1].section_label == "Details"

    empty_txt = tmp_path / "empty.txt"
    empty_txt.write_text("   \n\t  ", encoding="utf-8")
    empty_result = extract_text(empty_txt, "txt")
    assert empty_result.char_count == 0
    assert empty_result.segments == []
