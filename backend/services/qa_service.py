"""Single-document Q&A orchestration with strict grounding and citation verification."""

import re
import sqlite3
from datetime import UTC, datetime

from backend.ai.base import AIService, ChunkInput
from backend.core.exceptions import (
    DocumentNotReadyError,
    NotFoundError,
    ValidationError,
)
from backend.db import repository
from backend.schemas.ai import QAResponse, SourceReference, SummaryResponse
from backend.schemas.document import DocumentDetailResponse

_INSUFFICIENT_INFO_ANSWER = (
    "The selected document does not contain sufficient information to answer this question."
)
_MAX_EXCERPT_CHARS = 200
_MAX_SUMMARY_INPUT_CHARS = 12_000
_TOP_QA_CHUNKS = 6
_WORD_PATTERN = re.compile(r"[^\W_]+", re.UNICODE)
_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "did", "do", "does",
        "for", "from", "had", "has", "have", "how", "in", "is", "it", "its", "of",
        "on", "or", "that", "the", "their", "there", "these", "this", "to", "was",
        "were", "what", "when", "where", "which", "who", "why", "will", "with",
    }
)


def _extract_question_tokens(question: str) -> list[str]:
    """Extract deduplicated non-stopword alphanumeric tokens from a question."""
    seen: set[str] = set()
    tokens: list[str] = []
    for raw in _WORD_PATTERN.findall(question):
        lowered = raw.lower()
        if lowered not in _STOPWORDS and lowered not in seen:
            seen.add(lowered)
            tokens.append(raw)
    return tokens


def _to_chunk_input(row: sqlite3.Row) -> ChunkInput:
    """Convert a SQLite chunk row to an AIService ChunkInput DTO."""
    return ChunkInput(
        chunk_uid=row["chunk_uid"],
        chunk_index=row["chunk_index"],
        page_number=row["page_number"],
        section_label=row["section_label"],
        content=row["content"],
    )


def _format_excerpt(content: str) -> str:
    """Return a clean plain-text excerpt truncated to at most 200 characters."""
    collapsed = " ".join(content.split())
    if len(collapsed) <= _MAX_EXCERPT_CHARS:
        return collapsed
    return f"{collapsed[: _MAX_EXCERPT_CHARS - 3].rstrip()}..."


def _score_keyword_overlap(
    chunks: list[sqlite3.Row],
    tokens: list[str],
    exclude_uids: set[str],
) -> list[sqlite3.Row]:
    """Rank remaining chunks by distinct question keyword overlap."""
    lowered_tokens = [tok.lower() for tok in tokens]
    scored: list[tuple[int, int, sqlite3.Row]] = []
    for row in chunks:
        if row["chunk_uid"] in exclude_uids:
            continue
        text_lower = row["content"].lower()
        hits = sum(1 for tok in lowered_tokens if tok in text_lower)
        if hits > 0:
            scored.append((hits, -int(row["chunk_index"]), row))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored]


def _select_candidate_chunks(
    conn: sqlite3.Connection,
    document_id: str,
    tokens: list[str],
) -> tuple[list[sqlite3.Row], bool]:
    """Retrieve top relevant chunks for document_id and flag zero-evidence long docs."""
    all_chunks = repository.get_chunks_by_document(conn, document_id)
    if not all_chunks:
        return [], False
    if len(all_chunks) <= _TOP_QA_CHUNKS:
        return all_chunks, True

    selected: list[sqlite3.Row] = []
    seen_uids: set[str] = set()
    if tokens:
        fts_expr = " OR ".join(f'"{tok}"' for tok in tokens)
        for row in repository.search_document_chunks_fts(
            conn, document_id, fts_expr, limit=_TOP_QA_CHUNKS
        ):
            selected.append(row)
            seen_uids.add(row["chunk_uid"])

    if len(selected) < 3 and tokens:
        for row in _score_keyword_overlap(all_chunks, tokens, seen_uids):
            selected.append(row)
            seen_uids.add(row["chunk_uid"])
            if len(selected) >= _TOP_QA_CHUNKS:
                break

    if not selected:
        return [], False
    return selected[:_TOP_QA_CHUNKS], True


def _build_verified_citations(
    document_id: str,
    document_name: str,
    cited_uids: list[str],
    candidate_map: dict[str, sqlite3.Row],
) -> list[SourceReference]:
    """Hydrate verified SourceReference items strictly from retrieved chunks."""
    citations: list[SourceReference] = []
    seen: set[str] = set()
    for uid in cited_uids:
        if uid in seen or uid not in candidate_map:
            continue
        seen.add(uid)
        row = candidate_map[uid]
        citations.append(
            SourceReference(
                document_id=document_id,
                document_name=document_name,
                chunk_uid=row["chunk_uid"],
                chunk_index=row["chunk_index"],
                page_number=row["page_number"],
                section_label=row["section_label"],
                excerpt=_format_excerpt(row["content"]),
            )
        )
    return citations


def _require_ready_document(
    conn: sqlite3.Connection,
    document_id: str,
    operation: str = "Q&A",
) -> DocumentDetailResponse:
    """Fetch document metadata and enforce existence and ready status."""
    doc = repository.get_document_detail(conn, document_id)
    if doc is None:
        raise NotFoundError(f"Document '{document_id}' was not found.")
    if doc.status != "ready":
        raise DocumentNotReadyError(
            f"Document '{doc.display_name}' is not ready for {operation} (status: {doc.status})."
        )
    return doc


def _insufficient_response(
    doc: DocumentDetailResponse,
    question: str,
    answer: str = _INSUFFICIENT_INFO_ANSWER,
) -> QAResponse:
    """Construct a standardized insufficient-information QAResponse."""
    return QAResponse(
        document_id=doc.id,
        document_name=doc.display_name,
        question=question,
        answer=answer,
        sufficient_information=False,
        citations=[],
    )


def _validate_question(question: str) -> str:
    """Trim and validate question length bounds."""
    cleaned = question.strip()
    if not cleaned:
        raise ValidationError("Question cannot be empty.")
    if len(cleaned) > 1000:
        raise ValidationError("Question must be 1000 characters or fewer.")
    return cleaned


async def answer_document_question(
    conn: sqlite3.Connection,
    ai_service: AIService,
    *,
    document_id: str,
    question: str,
) -> QAResponse:
    """Answer a question strictly using passages from the single selected document."""
    cleaned_question = _validate_question(question)
    doc = _require_ready_document(conn, document_id)
    tokens = _extract_question_tokens(cleaned_question)
    candidate_rows, has_evidence = _select_candidate_chunks(conn, document_id, tokens)
    if not has_evidence or not candidate_rows:
        return _insufficient_response(doc, cleaned_question)

    passages = [_to_chunk_input(row) for row in candidate_rows]
    ai_output = await ai_service.answer_question(doc.display_name, cleaned_question, passages)
    candidate_map = {row["chunk_uid"]: row for row in candidate_rows}
    citations = _build_verified_citations(
        doc.id, doc.display_name, ai_output.cited_chunk_uids, candidate_map
    )

    if not ai_output.sufficient_information or not citations:
        fallback_answer = (
            ai_output.answer
            if not ai_output.sufficient_information and ai_output.answer.strip()
            else _INSUFFICIENT_INFO_ANSWER
        )
        return _insufficient_response(doc, cleaned_question, fallback_answer)

    return QAResponse(
        document_id=doc.id,
        document_name=doc.display_name,
        question=cleaned_question,
        answer=ai_output.answer,
        sufficient_information=True,
        citations=citations,
    )


def _sample_summary_passages(
    rows: list[sqlite3.Row],
    max_chars: int = _MAX_SUMMARY_INPUT_CHARS,
) -> list[ChunkInput]:
    """Select all chunks up to max_chars or sample start, middle, and end chunks."""
    if sum(len(row["content"]) for row in rows) <= max_chars:
        return [_to_chunk_input(row) for row in rows]
    if len(rows) == 1:
        first = _to_chunk_input(rows[0])
        return [first.model_copy(update={"content": first.content[:max_chars]})]

    chosen: dict[int, ChunkInput] = {}
    budget = 0
    for idx in (0, len(rows) - 1):
        chunk = _to_chunk_input(rows[idx])
        remaining = max_chars - budget
        if remaining <= 0:
            break
        if len(chunk.content) > remaining:
            chunk = chunk.model_copy(update={"content": chunk.content[:remaining]})
        chosen[idx] = chunk
        budget += len(chunk.content)

    step = max(1, (len(rows) - 2) // 10)
    for idx in range(1, len(rows) - 1, step):
        chunk = _to_chunk_input(rows[idx])
        if budget + len(chunk.content) <= max_chars:
            chosen[idx] = chunk
            budget += len(chunk.content)
    return [chosen[i] for i in sorted(chosen)]


async def generate_or_get_summary(
    conn: sqlite3.Connection,
    ai_service: AIService,
    *,
    document_id: str,
    force_refresh: bool = False,
) -> SummaryResponse:
    """Return a cached summary or generate and persist a grounded summary."""
    doc = _require_ready_document(conn, document_id, operation="summarization")
    if not force_refresh:
        cached = repository.get_summary(conn, document_id)
        if cached is not None:
            return SummaryResponse(
                document_id=doc.id,
                display_name=doc.display_name,
                summary_text=cached["summary_text"],
                model_name=cached["model_name"],
                generated_at=cached["generated_at"],
                cached=True,
            )

    chunks = repository.get_chunks_by_document(conn, document_id)
    passages = _sample_summary_passages(chunks)
    ai_output = await ai_service.summarize_document(doc.display_name, passages)
    generated_at = datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    repository.upsert_summary(
        conn,
        document_id=doc.id,
        summary_text=ai_output.summary_text,
        model_name=ai_output.model_name,
        generated_at=generated_at,
    )
    return SummaryResponse(
        document_id=doc.id,
        display_name=doc.display_name,
        summary_text=ai_output.summary_text,
        model_name=ai_output.model_name,
        generated_at=generated_at,
        cached=False,
    )
