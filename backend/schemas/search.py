"""Pydantic v2 schemas for library-wide keyword search and safe snippet offsets."""

from pydantic import BaseModel, Field, model_validator

from backend.schemas.document import DocumentFileType


class MatchOffset(BaseModel):
    """Half-open character range [start, end) within a plain-text snippet."""

    start: int = Field(ge=0)
    end: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_bounds(self) -> "MatchOffset":
        """Ensure end index is strictly greater than start index."""
        if self.end <= self.start:
            raise ValueError("MatchOffset.end must be greater than MatchOffset.start.")
        return self


class SearchSnippet(BaseModel):
    """Plain-text matching passage snippet with safe client highlighting metadata."""

    chunk_uid: str
    chunk_index: int = Field(ge=0)
    page_number: int | None = None
    section_label: str | None = None
    snippet: str
    match_offsets: list[MatchOffset] = Field(default_factory=list)
    matched_terms: list[str] = Field(default_factory=list)


class SearchResultItem(BaseModel):
    """Ranked document match grouping up to three contextual snippets."""

    document_id: str
    display_name: str
    file_type: DocumentFileType
    uploaded_at: str
    match_count: int = Field(ge=1)
    snippets: list[SearchSnippet]


class SearchResponse(BaseModel):
    """Response payload for GET /api/search."""

    query: str
    results: list[SearchResultItem]
    total_documents: int = Field(ge=0)
