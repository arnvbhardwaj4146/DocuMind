"""Business service orchestrating document upload, extraction, library, and deletion."""

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.core.exceptions import NotFoundError
from backend.db import repository
from backend.schemas.document import (
    DeleteDocumentResponse,
    DocumentDetailResponse,
    DocumentFileType,
    DocumentItem,
    DocumentListResponse,
    DocumentStatus,
    SortByField,
    SortOrder,
)
from backend.services.chunker import ChunkRecord, chunk_segments
from backend.services.file_validator import ValidatedUpload, validate_upload
from backend.services.text_extractor import ExtractionResult, extract_text

_EMPTY_DOCUMENT_MESSAGE = (
    "No readable text was found in this document (the file may be blank or scanned images)."
)


def _utc_now_iso() -> str:
    """Return current UTC timestamp formatted in ISO-8601 with Z suffix."""
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _prepare_chunks_and_status(
    document_id: str,
    extraction: ExtractionResult,
) -> tuple[DocumentStatus, str | None, list[ChunkRecord]]:
    """Determine document readiness status and build chunks from extraction output."""
    if extraction.char_count == 0:
        return "empty", _EMPTY_DOCUMENT_MESSAGE, []
    return "ready", None, chunk_segments(document_id, extraction.segments)


def _build_doc_record(
    validated: ValidatedUpload,
    extraction: ExtractionResult,
    status: DocumentStatus,
    status_message: str | None,
    uploaded_at: str,
) -> dict[str, Any]:
    """Assemble database record dictionary for an accepted document."""
    return {
        "id": validated.document_id,
        "display_name": validated.display_name,
        "stored_filename": validated.stored_filename,
        "file_type": validated.file_type,
        "file_size_bytes": validated.file_size_bytes,
        "status": status,
        "status_message": status_message,
        "page_count": extraction.page_count,
        "char_count": extraction.char_count,
        "uploaded_at": uploaded_at,
    }


def upload_document(
    conn: sqlite3.Connection,
    *,
    upload_dir: Path,
    max_upload_bytes: int,
    filename: str | None,
    raw_bytes: bytes,
) -> DocumentItem:
    """Validate, extract, chunk, and persist an uploaded document safely."""
    validated = validate_upload(filename, raw_bytes, max_upload_bytes)
    upload_dir.mkdir(parents=True, exist_ok=True)
    disk_path = upload_dir / validated.stored_filename

    try:
        disk_path.write_bytes(validated.content)
        extraction = extract_text(disk_path, validated.file_type)
        status, status_message, chunks = _prepare_chunks_and_status(
            validated.document_id, extraction
        )
        uploaded_at = _utc_now_iso()
        doc_record = _build_doc_record(validated, extraction, status, status_message, uploaded_at)
        repository.create_document_with_chunks(conn, doc_record, chunks)
    except Exception:
        disk_path.unlink(missing_ok=True)
        raise

    return DocumentItem(
        id=validated.document_id,
        display_name=validated.display_name,
        file_type=validated.file_type,
        file_size_bytes=validated.file_size_bytes,
        status=status,
        status_message=status_message,
        page_count=extraction.page_count,
        char_count=extraction.char_count,
        uploaded_at=uploaded_at,
        has_summary=False,
    )


def list_library_documents(
    conn: sqlite3.Connection,
    *,
    sort_by: SortByField = "uploaded_at",
    sort_order: SortOrder = "desc",
    file_type: DocumentFileType | None = None,
    status: DocumentStatus | None = None,
    name_filter: str | None = None,
) -> DocumentListResponse:
    """Return sorted and filtered documents for the library view."""
    items = repository.list_documents(
        conn,
        sort_by=sort_by,
        sort_order=sort_order,
        file_type=file_type,
        status=status,
        name_filter=name_filter,
    )
    return DocumentListResponse(items=items, total=len(items))


def get_document_detail(
    conn: sqlite3.Connection,
    document_id: str,
) -> DocumentDetailResponse:
    """Return document metadata and optional summary or raise NotFoundError."""
    detail = repository.get_document_detail(conn, document_id)
    if detail is None:
        raise NotFoundError(f"Document '{document_id}' was not found.")
    return detail


def delete_document(
    conn: sqlite3.Connection,
    *,
    upload_dir: Path,
    document_id: str,
) -> DeleteDocumentResponse:
    """Delete a document's database records and stored file from disk."""
    stored_filename = repository.delete_document(conn, document_id)
    if stored_filename is None:
        raise NotFoundError(f"Document '{document_id}' was not found.")

    (upload_dir / stored_filename).unlink(missing_ok=True)
    return DeleteDocumentResponse(deleted=True, id=document_id)
