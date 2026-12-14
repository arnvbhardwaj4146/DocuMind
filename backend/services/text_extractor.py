"""Text extraction for PDF, DOCX, TXT, and Markdown documents."""

from dataclasses import dataclass
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from backend.core.exceptions import CorruptedFileError
from backend.schemas.document import DocumentFileType


@dataclass(frozen=True)
class ExtractedSegment:
    """Extracted text segment preserving page or section locator metadata."""

    text: str
    page_number: int | None = None
    section_label: str | None = None


@dataclass(frozen=True)
class ExtractionResult:
    """Result of document text extraction across all segments."""

    segments: list[ExtractedSegment]
    page_count: int | None = None
    char_count: int = 0


def _extract_pdf(file_path: Path) -> ExtractionResult:
    """Extract per-page text from a PDF, rejecting encrypted or corrupted files."""
    try:
        reader = PdfReader(str(file_path))
    except (PdfReadError, Exception) as exc:
        raise CorruptedFileError("Unable to read the uploaded PDF file.") from exc

    if reader.is_encrypted:
        raise CorruptedFileError(
            "Password-protected PDF files cannot be processed. Please remove encryption first."
        )

    segments: list[ExtractedSegment] = []
    try:
        for page_num, page in enumerate(reader.pages, start=1):
            raw_text = (page.extract_text() or "").strip()
            if raw_text:
                segments.append(ExtractedSegment(text=raw_text, page_number=page_num))
        page_count = len(reader.pages)
    except (PdfReadError, Exception) as exc:
        raise CorruptedFileError("Unable to extract text from the uploaded PDF file.") from exc

    char_count = sum(len(seg.text) for seg in segments)
    return ExtractionResult(segments=segments, page_count=page_count, char_count=char_count)


def _extract_docx(file_path: Path) -> ExtractionResult:
    """Extract paragraphs and table text from a DOCX file with heading sections."""
    try:
        doc = DocxDocument(str(file_path))
    except Exception as exc:
        raise CorruptedFileError("Unable to read the uploaded DOCX file.") from exc

    segments: list[ExtractedSegment] = []
    current_section: str | None = None
    buffer: list[str] = []

    def _flush_buffer() -> None:
        joined = "\n".join(buffer).strip()
        if joined:
            segments.append(ExtractedSegment(text=joined, section_label=current_section))
        buffer.clear()

    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = para.style.name if para.style else ""
        if style_name.startswith("Heading"):
            _flush_buffer()
            current_section = text[:120]
        buffer.append(text)

    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                buffer.append(row_text)

    _flush_buffer()
    char_count = sum(len(seg.text) for seg in segments)
    return ExtractionResult(segments=segments, page_count=None, char_count=char_count)


def _extract_markdown(raw_text: str) -> ExtractionResult:
    """Extract Markdown text split into sections by ATX headings."""
    segments: list[ExtractedSegment] = []
    current_section: str | None = None
    buffer: list[str] = []

    for line in raw_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") and stripped.lstrip("#").startswith(" "):
            joined = "\n".join(buffer).strip()
            if joined:
                segments.append(ExtractedSegment(text=joined, section_label=current_section))
            buffer.clear()
            current_section = stripped.lstrip("#").strip()[:120] or None
        buffer.append(line)

    tail = "\n".join(buffer).strip()
    if tail:
        segments.append(ExtractedSegment(text=tail, section_label=current_section))

    char_count = sum(len(seg.text) for seg in segments)
    return ExtractionResult(segments=segments, page_count=None, char_count=char_count)


def _extract_plain_text(file_path: Path, is_markdown: bool) -> ExtractionResult:
    """Decode UTF-8 text/Markdown and segment content cleanly."""
    try:
        raw_text = file_path.read_bytes().decode("utf-8-sig")
    except (UnicodeDecodeError, OSError) as exc:
        raise CorruptedFileError("Unable to decode the uploaded text file as UTF-8.") from exc

    if not raw_text.strip():
        return ExtractionResult(segments=[], page_count=None, char_count=0)
    if is_markdown:
        return _extract_markdown(raw_text)

    cleaned = raw_text.strip()
    return ExtractionResult(
        segments=[ExtractedSegment(text=cleaned, section_label=None)],
        page_count=None,
        char_count=len(cleaned),
    )


def extract_text(file_path: Path, file_type: DocumentFileType) -> ExtractionResult:
    """Extract readable text segments and locator metadata for supported file types."""
    if file_type == "pdf":
        return _extract_pdf(file_path)
    if file_type == "docx":
        return _extract_docx(file_path)
    return _extract_plain_text(file_path, is_markdown=(file_type == "md"))
