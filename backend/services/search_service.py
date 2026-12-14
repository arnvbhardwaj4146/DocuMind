"""Keyword search orchestration with FTS5 sanitization and safe snippet offsets."""

import re
import sqlite3
from collections import defaultdict
from typing import Any

from backend.core.exceptions import ValidationError
from backend.db import repository
from backend.schemas.search import (
    MatchOffset,
    SearchResponse,
    SearchResultItem,
    SearchSnippet,
)

_MAX_SNIPPET_CHARS = 220
_MAX_SNIPPETS_PER_DOC = 3
_WORD_PATTERN = re.compile(r"[^\W_]+", re.UNICODE)


def sanitize_fts_tokens(raw_query: str) -> list[str]:
    """Validate query bounds and extract FTS5-safe alphanumeric word tokens."""
    stripped = raw_query.strip()
    if not stripped:
        raise ValidationError("Search query cannot be empty.")
    if len(stripped) > 1000:
        raise ValidationError("Search query must be 1000 characters or fewer.")

    seen: set[str] = set()
    tokens: list[str] = []
    for tok in _WORD_PATTERN.findall(stripped):
        lowered = tok.lower()
        if lowered not in seen:
            seen.add(lowered)
            tokens.append(tok)
    return tokens


def build_fts_match_expression(tokens: list[str]) -> str:
    """Quote each sanitized token so FTS5 operators cannot trigger syntax errors."""
    return " ".join(f'"{tok}"' for tok in tokens)


def _extract_window(content: str, tokens: list[str]) -> str:
    """Extract a bounded plain-text window centered around the earliest match."""
    collapsed = " ".join(content.split())
    if len(collapsed) <= _MAX_SNIPPET_CHARS:
        return collapsed

    lowered = collapsed.lower()
    positions = [lowered.find(tok.lower()) for tok in tokens if lowered.find(tok.lower()) >= 0]
    anchor = min(positions) if positions else 0

    half = _MAX_SNIPPET_CHARS // 2
    start = max(0, anchor - half)
    end = min(len(collapsed), start + _MAX_SNIPPET_CHARS)
    if end == len(collapsed):
        start = max(0, end - _MAX_SNIPPET_CHARS)

    if start > 0:
        space_idx = collapsed.find(" ", start)
        if 0 <= space_idx < anchor:
            start = space_idx + 1
    if end < len(collapsed):
        space_idx = collapsed.rfind(" ", start, end)
        if space_idx > anchor:
            end = space_idx

    prefix = "..." if start > 0 else ""
    suffix = "..." if end < len(collapsed) else ""
    return f"{prefix}{collapsed[start:end].strip()}{suffix}"


def compute_match_offsets(
    snippet: str,
    tokens: list[str],
) -> tuple[list[MatchOffset], list[str]]:
    """Compute sorted non-overlapping [start, end) character offsets on snippet."""
    if not snippet or not tokens:
        return [], []
    ordered_tokens = sorted(tokens, key=len, reverse=True)
    joined = "|".join(re.escape(tok) for tok in ordered_tokens)
    pattern = re.compile(rf"\b(?:{joined})\b", re.IGNORECASE)

    offsets: list[MatchOffset] = []
    matched_terms: list[str] = []
    seen_terms: set[str] = set()
    for match in pattern.finditer(snippet):
        offsets.append(MatchOffset(start=match.start(), end=match.end()))
        term_lower = match.group(0).lower()
        if term_lower not in seen_terms:
            seen_terms.add(term_lower)
            matched_terms.append(match.group(0))
    return offsets, matched_terms


def _build_snippet(row: sqlite3.Row, tokens: list[str]) -> SearchSnippet:
    """Create a SearchSnippet with plain text and non-overlapping match offsets."""
    snippet_text = _extract_window(row["content"], tokens)
    offsets, matched_terms = compute_match_offsets(snippet_text, tokens)
    return SearchSnippet(
        chunk_uid=row["chunk_uid"],
        chunk_index=row["chunk_index"],
        page_number=row["page_number"],
        section_label=row["section_label"],
        snippet=snippet_text,
        match_offsets=offsets,
        matched_terms=matched_terms,
    )


def search_documents(
    conn: sqlite3.Connection,
    query: str,
    *,
    limit: int = 20,
) -> SearchResponse:
    """Search ready documents via FTS5 and group ranked snippets by document."""
    cleaned_query = query.strip()
    tokens = sanitize_fts_tokens(cleaned_query)
    if not tokens:
        return SearchResponse(query=cleaned_query, results=[], total_documents=0)

    fts_expr = build_fts_match_expression(tokens)
    rows = repository.search_chunks_fts(conn, fts_expr)
    grouped: dict[str, dict[str, Any]] = defaultdict(dict)
    doc_order: list[str] = []

    for row in rows:
        doc_id = row["document_id"]
        if doc_id not in grouped:
            if len(doc_order) >= limit:
                continue
            doc_order.append(doc_id)
            grouped[doc_id] = {
                "document_id": doc_id,
                "display_name": row["display_name"],
                "file_type": row["file_type"],
                "uploaded_at": row["uploaded_at"],
                "match_count": 0,
                "snippets": [],
            }
        entry = grouped[doc_id]
        entry["match_count"] += 1
        if len(entry["snippets"]) < _MAX_SNIPPETS_PER_DOC:
            entry["snippets"].append(_build_snippet(row, tokens))

    results = [SearchResultItem(**grouped[doc_id]) for doc_id in doc_order]
    return SearchResponse(query=cleaned_query, results=results, total_documents=len(results))
