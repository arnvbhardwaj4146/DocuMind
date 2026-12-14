"""FastAPI routes for document upload, listing, detail lookup, and deletion."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, File, Query, UploadFile, status

from backend.api.dependencies import get_db_dep, get_settings_dep
from backend.core.config import Settings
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
from backend.services import document_service

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentItem, status_code=status.HTTP_201_CREATED)
async def upload_document_endpoint(
    file: Annotated[UploadFile, File(...)],
    settings: Annotated[Settings, Depends(get_settings_dep)],
    db: Annotated[sqlite3.Connection, Depends(get_db_dep)],
) -> DocumentItem:
    """Upload, validate, extract, chunk, and store a document."""
    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    return document_service.upload_document(
        db,
        upload_dir=settings.upload_dir,
        max_upload_bytes=settings.max_upload_bytes,
        filename=file.filename,
        raw_bytes=raw_bytes,
    )


@router.get("", response_model=DocumentListResponse)
def list_documents_endpoint(
    db: Annotated[sqlite3.Connection, Depends(get_db_dep)],
    sort_by: Annotated[SortByField, Query()] = "uploaded_at",
    sort_order: Annotated[SortOrder, Query()] = "desc",
    file_type: Annotated[DocumentFileType | None, Query()] = None,
    status_filter: Annotated[DocumentStatus | None, Query(alias="status")] = None,
    name_filter: Annotated[str | None, Query()] = None,
) -> DocumentListResponse:
    """List documents with optional sorting and filtering."""
    return document_service.list_library_documents(
        db,
        sort_by=sort_by,
        sort_order=sort_order,
        file_type=file_type,
        status=status_filter,
        name_filter=name_filter,
    )


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document_detail_endpoint(
    document_id: str,
    db: Annotated[sqlite3.Connection, Depends(get_db_dep)],
) -> DocumentDetailResponse:
    """Return metadata and optional cached summary for a single document."""
    return document_service.get_document_detail(db, document_id)


@router.delete("/{document_id}", response_model=DeleteDocumentResponse)
def delete_document_endpoint(
    document_id: str,
    settings: Annotated[Settings, Depends(get_settings_dep)],
    db: Annotated[sqlite3.Connection, Depends(get_db_dep)],
) -> DeleteDocumentResponse:
    """Delete a document, its extracted chunks/summaries, and its stored file."""
    return document_service.delete_document(
        db,
        upload_dir=settings.upload_dir,
        document_id=document_id,
    )
