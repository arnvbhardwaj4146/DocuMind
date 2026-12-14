"""Pydantic v2 schemas for document upload, library listing, detail, and deletion."""

from typing import Literal

from pydantic import BaseModel, Field

DocumentFileType = Literal["pdf", "docx", "txt", "md"]
DocumentStatus = Literal["processing", "ready", "empty", "error"]
SortByField = Literal["uploaded_at", "name", "file_type"]
SortOrder = Literal["asc", "desc"]


class DocumentItem(BaseModel):
    """Canonical document summary representation across upload and list endpoints."""

    id: str
    display_name: str
    file_type: DocumentFileType
    file_size_bytes: int = Field(gt=0, le=10_485_760)
    status: DocumentStatus
    status_message: str | None = None
    page_count: int | None = None
    char_count: int = Field(default=0, ge=0)
    uploaded_at: str
    has_summary: bool = False


class DocumentListResponse(BaseModel):
    """Response payload for sorted and filtered document library queries."""

    items: list[DocumentItem]
    total: int = Field(ge=0)


class SummaryMeta(BaseModel):
    """Cached summary metadata embedded in document detail responses."""

    summary_text: str
    model_name: str | None = None
    generated_at: str


class DocumentDetailResponse(BaseModel):
    """Detailed single-document response including optional cached summary."""

    id: str
    display_name: str
    file_type: DocumentFileType
    file_size_bytes: int = Field(gt=0, le=10_485_760)
    status: DocumentStatus
    status_message: str | None = None
    page_count: int | None = None
    char_count: int = Field(default=0, ge=0)
    uploaded_at: str
    summary: SummaryMeta | None = None


class DeleteDocumentResponse(BaseModel):
    """Confirmation payload returned after cascading document deletion."""

    deleted: bool
    id: str
