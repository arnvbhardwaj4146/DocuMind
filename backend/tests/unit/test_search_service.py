"""Unit tests for FTS5 query sanitization, snippet windowing, and match offsets."""

import pytest

from backend.core.exceptions import ValidationError
from backend.services.search_service import (
    build_fts_match_expression,
    compute_match_offsets,
    sanitize_fts_tokens,
    search_documents,
)


def test_sanitize_fts_tokens_strips_operators_and_deduplicates() -> None:
    """Verify FTS5 operators/punctuation are neutralized and tokens deduplicated."""
    tokens = sanitize_fts_tokens('  "neural" AND (network*) OR network:NEAR/2  ')
    assert tokens == ["neural", "AND", "network", "OR", "NEAR", "2"]
    assert build_fts_match_expression(tokens) == '"neural" "AND" "network" "OR" "NEAR" "2"'


def test_sanitize_fts_tokens_rejects_blank_and_overlong_queries() -> None:
    """Verify whitespace-only and >1000-char queries raise ValidationError."""
    with pytest.raises(ValidationError) as blank_exc:
        sanitize_fts_tokens("   \t\n  ")
    assert blank_exc.value.status_code == 400
    assert blank_exc.value.error_code == "INVALID_QUERY"

    with pytest.raises(ValidationError):
        sanitize_fts_tokens("a" * 1001)


def test_punctuation_only_query_returns_empty_results_safely(db_connection) -> None:
    """Verify punctuation-only query does not crash SQLite FTS5."""
    response = search_documents(db_connection, "??? --- ***")
    assert response.results == []
    assert response.total_documents == 0


def test_compute_match_offsets_returns_exact_non_overlapping_bounds() -> None:
    """Verify offsets match whole-word tokens and contain no HTML markup."""
    snippet = "...a neural network learns weights and a network evaluates..."
    offsets, terms = compute_match_offsets(snippet, ["neural", "network", "a"])

    assert "<" not in snippet
    assert [snippet[o.start : o.end] for o in offsets] == [
        "a",
        "neural",
        "network",
        "a",
        "network",
    ]
    assert terms == ["a", "neural", "network"]
