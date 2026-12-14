"""Provider-agnostic AI service protocol and data transfer objects."""

from typing import Protocol

from pydantic import BaseModel, Field


class ChunkInput(BaseModel):
    """Passage chunk passed to the AI service with stable citation metadata."""

    chunk_uid: str
    chunk_index: int
    page_number: int | None = None
    section_label: str | None = None
    content: str


class AISummaryOutput(BaseModel):
    """Structured summary output returned by an AIService implementation."""

    summary_text: str
    model_name: str | None = None


class AIQAOutput(BaseModel):
    """Structured single-document Q&A output returned by an AIService implementation."""

    answer: str
    sufficient_information: bool
    cited_chunk_uids: list[str] = Field(default_factory=list)


class AIService(Protocol):
    """Replaceable AI provider contract for summarization and single-document Q&A."""

    async def summarize_document(
        self,
        document_name: str,
        passages: list[ChunkInput],
    ) -> AISummaryOutput:
        """Generate a concise summary grounded exclusively in the provided passages."""

    async def answer_question(
        self,
        document_name: str,
        question: str,
        passages: list[ChunkInput],
    ) -> AIQAOutput:
        """Answer a question strictly from provided passages with cited chunk UIDs."""
