"""Unit tests for single-document Q&A retrieval, citation checks, and fallbacks."""

import pytest

from backend.ai.base import AIQAOutput, AISummaryOutput, ChunkInput
from backend.ai.mock_ai import MockAIService
from backend.core.exceptions import DocumentNotReadyError, NotFoundError, ValidationError
from backend.db import repository
from backend.services.chunker import ChunkRecord
from backend.services.qa_service import answer_document_question, generate_or_get_summary


def _seed_document(db_connection, doc_id: str, name: str, texts: list[str], status: str = "ready"):
    """Insert a test document with ordered chunks into isolated SQLite."""
    chunks = [
        ChunkRecord(
            chunk_uid=f"{doc_id}:{idx}",
            chunk_index=idx,
            page_number=idx + 1,
            section_label=f"Section {idx + 1}",
            content=text,
        )
        for idx, text in enumerate(texts)
    ]
    repository.create_document_with_chunks(
        db_connection,
        {
            "id": doc_id,
            "display_name": name,
            "stored_filename": f"{doc_id}.pdf",
            "file_type": "pdf",
            "file_size_bytes": 1024,
            "status": status,
            "status_message": None,
            "page_count": len(texts) or 1,
            "char_count": sum(len(t) for t in texts),
            "uploaded_at": "2026-12-13T16:00:00Z",
        },
        chunks,
    )


class _HallucinatingAIService:
    """Fake AI returning invalid or empty chunk UIDs while claiming sufficiency."""

    def __init__(self, cited_uids: list[str]) -> None:
        self._cited_uids = cited_uids

    async def summarize_document(self, document_name: str, passages: list[ChunkInput]):
        return AISummaryOutput(summary_text="unused", model_name="fake")

    async def answer_question(
        self, document_name: str, question: str, passages: list[ChunkInput]
    ) -> AIQAOutput:
        return AIQAOutput(
            answer="Claimed answer without valid citations.",
            sufficient_information=True,
            cited_chunk_uids=self._cited_uids,
        )


@pytest.mark.anyio
async def test_qa_retrieves_from_single_document_and_hydrates_citations(db_connection) -> None:
    """Verify Q&A grounds answers in selected doc chunks and truncates long excerpts."""
    long_chunk = "Limitations include small sample size and short study duration. " * 6
    _seed_document(db_connection, "doc-a", "study.pdf", [long_chunk])
    _seed_document(db_connection, "doc-b", "other.pdf", ["Budget for 2024 was 50 million."])

    # Confirm get_chunks_by_uids never leaks chunks across documents
    cross_rows = repository.get_chunks_by_uids(db_connection, "doc-a", ["doc-b:0", "doc-a:0"])
    assert [row["chunk_uid"] for row in cross_rows] == ["doc-a:0"]

    result = await answer_document_question(
        db_connection,
        MockAIService(),
        document_id="doc-a",
        question="What limitations are noted in the study?",
    )
    assert result.sufficient_information is True
    assert result.document_id == "doc-a"
    assert result.document_name == "study.pdf"
    assert len(result.citations) == 1
    cit = result.citations[0]
    assert cit.chunk_uid == "doc-a:0"
    assert cit.page_number == 1
    assert cit.section_label == "Section 1"
    assert len(cit.excerpt) <= 200


@pytest.mark.anyio
async def test_qa_rejects_hallucinated_and_missing_citations(db_connection) -> None:
    """Verify fabricated or empty cited_chunk_uids trigger insufficient-info fallback."""
    _seed_document(db_connection, "doc-1", "paper.pdf", ["Neural networks learn weights."])

    hallucinated = await answer_document_question(
        db_connection,
        _HallucinatingAIService(["other-doc:99"]),
        document_id="doc-1",
        question="How do neural networks learn?",
    )
    assert hallucinated.sufficient_information is False
    assert hallucinated.citations == []
    assert "does not contain sufficient information" in hallucinated.answer

    empty_cits = await answer_document_question(
        db_connection,
        _HallucinatingAIService([]),
        document_id="doc-1",
        question="How do neural networks learn?",
    )
    assert empty_cits.sufficient_information is False
    assert empty_cits.citations == []


@pytest.mark.anyio
async def test_qa_long_document_top_6_retrieval_and_pre_ai_gate(db_connection) -> None:
    """Verify >6 chunk documents retrieve matching chunks and skip AI on zero overlap."""
    chunks = [f"Filler paragraph {i} about general background." for i in range(8)]
    chunks[6] = "The conclusion states quantum cryptography prevents eavesdropping."
    _seed_document(db_connection, "long-doc", "long.pdf", chunks)

    hit = await answer_document_question(
        db_connection,
        MockAIService(),
        document_id="long-doc",
        question="What does quantum cryptography prevent?",
    )
    assert hit.sufficient_information is True
    assert hit.citations[0].chunk_uid == "long-doc:6"

    miss = await answer_document_question(
        db_connection,
        MockAIService(),
        document_id="long-doc",
        question="What is the recipe for sourdough bread?",
    )
    assert miss.sufficient_information is False
    assert miss.citations == []


@pytest.mark.anyio
async def test_qa_validation_not_found_and_not_ready_errors(db_connection) -> None:
    """Verify blank query, missing doc, and empty doc raise expected domain errors."""
    _seed_document(db_connection, "empty-doc", "blank.pdf", [], status="empty")

    with pytest.raises(ValidationError):
        await answer_document_question(
            db_connection, MockAIService(), document_id="empty-doc", question="   "
        )

    with pytest.raises(NotFoundError):
        await answer_document_question(
            db_connection, MockAIService(), document_id="missing", question="Hello?"
        )

    with pytest.raises(DocumentNotReadyError):
        await answer_document_question(
            db_connection, MockAIService(), document_id="empty-doc", question="Hello?"
        )


class _SpySummaryAI:
    """Spy AIService tracking calls and sampled character totals."""

    def __init__(self) -> None:
        self.calls: list[list[ChunkInput]] = []

    async def summarize_document(
        self, document_name: str, passages: list[ChunkInput]
    ) -> AISummaryOutput:
        self.calls.append(passages)
        return AISummaryOutput(
            summary_text=f"Summary #{len(self.calls)} for {document_name}",
            model_name="spy-model",
        )

    async def answer_question(
        self, document_name: str, question: str, passages: list[ChunkInput]
    ) -> AIQAOutput:
        return AIQAOutput(answer="", sufficient_information=False, cited_chunk_uids=[])


@pytest.mark.anyio
async def test_summary_caches_and_refreshes_on_force_refresh(db_connection) -> None:
    """Verify summary returns cached=True on revisit and refreshes when forced."""
    _seed_document(db_connection, "doc-sum", "notes.pdf", ["Key findings on page one."])
    spy = _SpySummaryAI()

    first = await generate_or_get_summary(db_connection, spy, document_id="doc-sum")
    assert first.cached is False
    assert first.summary_text == "Summary #1 for notes.pdf"
    assert len(spy.calls) == 1

    second = await generate_or_get_summary(db_connection, spy, document_id="doc-sum")
    assert second.cached is True
    assert second.summary_text == "Summary #1 for notes.pdf"
    assert len(spy.calls) == 1  # AIService NOT called on cache hit

    refreshed = await generate_or_get_summary(
        db_connection, spy, document_id="doc-sum", force_refresh=True
    )
    assert refreshed.cached is False
    assert refreshed.summary_text == "Summary #2 for notes.pdf"
    assert len(spy.calls) == 2


@pytest.mark.anyio
async def test_summary_samples_long_documents_within_12000_char_budget(db_connection) -> None:
    """Verify long documents >12,000 chars are bounded and include start and end chunks."""
    long_chunks = [f"Chunk {i}: " + ("x" * 780) for i in range(30)]  # ~24,000 chars
    _seed_document(db_connection, "big-doc", "big.pdf", long_chunks)
    spy = _SpySummaryAI()

    result = await generate_or_get_summary(db_connection, spy, document_id="big-doc")
    assert result.cached is False
    passed_passages = spy.calls[0]
    total_chars = sum(len(p.content) for p in passed_passages)
    assert total_chars <= 12_000
    assert passed_passages[0].chunk_index == 0
    assert passed_passages[-1].chunk_index == 29


@pytest.mark.anyio
async def test_summary_missing_and_not_ready_raise_domain_errors(db_connection) -> None:
    """Verify summary generation rejects missing or non-ready documents."""
    _seed_document(db_connection, "empty-sum", "blank.pdf", [], status="empty")

    with pytest.raises(NotFoundError):
        await generate_or_get_summary(db_connection, MockAIService(), document_id="missing")

    with pytest.raises(DocumentNotReadyError):
        await generate_or_get_summary(db_connection, MockAIService(), document_id="empty-sum")
