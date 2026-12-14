"""Pydantic v2 schemas for single-document Q&A and AI summarization."""

from pydantic import BaseModel, Field


class SummaryRequest(BaseModel):
    """Request body for generating or retrieving a document summary."""

    force_refresh: bool = False


class SummaryResponse(BaseModel):
    """Response payload for POST /api/documents/{document_id}/summary."""

    document_id: str
    display_name: str
    summary_text: str
    model_name: str | None = None
    generated_at: str
    cached: bool


class QARequest(BaseModel):
    """Request body for single-document natural-language question answering."""

    question: str = Field(min_length=1, max_length=1000)


class SourceReference(BaseModel):
    """Verified citation pointing to a passage inside the selected document."""

    document_id: str
    document_name: str
    chunk_uid: str
    chunk_index: int = Field(ge=0)
    page_number: int | None = None
    section_label: str | None = None
    excerpt: str


class QAResponse(BaseModel):
    """Structured answer response for POST /api/documents/{document_id}/qa."""

    document_id: str
    document_name: str
    question: str
    answer: str
    sufficient_information: bool
    citations: list[SourceReference] = Field(default_factory=list)
