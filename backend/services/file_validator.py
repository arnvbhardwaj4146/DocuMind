"""Upload file validation, signature verification, and filename sanitization."""

import io
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from backend.core.exceptions import (
    CorruptedFileError,
    EmptyFileError,
    FileTooLargeError,
    UnsupportedFileTypeError,
)
from backend.schemas.document import DocumentFileType

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({"pdf", "docx", "txt", "md"})
_MAX_DISPLAY_NAME_LEN = 255
_MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB zip-bomb guard


@dataclass(frozen=True)
class ValidatedUpload:
    """Validated upload metadata and bytes ready for temporary disk storage."""

    document_id: str
    display_name: str
    stored_filename: str
    file_type: DocumentFileType
    file_size_bytes: int
    content: bytes


def sanitize_display_name(raw_filename: str | None, fallback_ext: str) -> str:
    """Strip path traversal prefixes and control chars while keeping a readable name."""
    normalized = (raw_filename or "").replace("\\", "/")
    base_name = normalized.rsplit("/", 1)[-1]
    cleaned = "".join(
        ch for ch in base_name if ord(ch) >= 32 and ord(ch) != 127 and ch not in {"/", "\\"}
    ).strip()

    if not cleaned or cleaned in {".", ".."}:
        return f"untitled.{fallback_ext}"

    stem = Path(cleaned).stem.strip(" .")
    suffix = Path(cleaned).suffix
    if not stem:
        return f"untitled{suffix or f'.{fallback_ext}'}"

    if len(cleaned) > _MAX_DISPLAY_NAME_LEN:
        max_stem_len = max(1, _MAX_DISPLAY_NAME_LEN - len(suffix))
        return f"{stem[:max_stem_len]}{suffix}"
    return cleaned


def _extract_extension(raw_filename: str | None) -> DocumentFileType:
    """Validate and return normalized lowercase extension without leading dot."""
    normalized = (raw_filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    ext = Path(normalized).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        raise UnsupportedFileTypeError(
            "Unsupported file type. Allowed formats: .pdf, .docx, .txt, and .md."
        )
    return ext  # type: ignore[return-value]


def _verify_pdf_signature(content: bytes) -> None:
    """Verify PDF magic header appears within the leading 1024 bytes."""
    if b"%PDF-" not in content[:1024]:
        raise UnsupportedFileTypeError("File content does not match a valid PDF document.")


def _verify_docx_structure(content: bytes) -> None:
    """Verify DOCX ZIP container signature and required word/document.xml entry."""
    if not content.startswith(b"PK\x03\x04"):
        raise UnsupportedFileTypeError("File content does not match a valid DOCX document.")
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            infos = archive.infolist()
            if sum(info.file_size for info in infos) > _MAX_DOCX_UNCOMPRESSED_BYTES:
                raise UnsupportedFileTypeError(
                    "The uploaded DOCX archive exceeds safe uncompressed size limits."
                )
            if "word/document.xml" not in {info.filename for info in infos}:
                raise UnsupportedFileTypeError(
                    "File is not a valid Word (.docx) document."
                )
    except zipfile.BadZipFile as exc:
        raise CorruptedFileError("The uploaded DOCX file appears corrupted or incomplete.") from exc


def _verify_text_encoding(content: bytes) -> None:
    """Reject binary payloads and invalid UTF-8 sequences for TXT/MD uploads."""
    if b"\x00" in content:
        raise UnsupportedFileTypeError("Binary content is not allowed in TXT or MD files.")
    try:
        content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise CorruptedFileError(
            "The uploaded text file could not be decoded as valid UTF-8."
        ) from exc


def validate_upload(
    raw_filename: str | None,
    content: bytes,
    max_upload_bytes: int,
) -> ValidatedUpload:
    """Validate size, extension, file header/encoding, and sanitize filename."""
    file_size = len(content)
    if file_size == 0:
        raise EmptyFileError("Uploaded file is empty (0 bytes).")
    if file_size > max_upload_bytes:
        raise FileTooLargeError("Uploaded file exceeds the maximum allowed size of 10 MB.")

    file_type = _extract_extension(raw_filename)
    if file_type == "pdf":
        _verify_pdf_signature(content)
    elif file_type == "docx":
        _verify_docx_structure(content)
    else:
        _verify_text_encoding(content)

    doc_id = str(uuid.uuid4())
    display_name = sanitize_display_name(raw_filename, file_type)
    stored_filename = f"{doc_id}.{file_type}"
    return ValidatedUpload(
        document_id=doc_id,
        display_name=display_name,
        stored_filename=stored_filename,
        file_type=file_type,
        file_size_bytes=file_size,
        content=content,
    )
