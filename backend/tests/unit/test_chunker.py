"""Unit tests for overlapping passage chunking and locator preservation."""

from backend.services.chunker import chunk_segments
from backend.services.text_extractor import ExtractedSegment


def test_chunk_segments_splits_with_overlap_and_sequential_uids() -> None:
    """Verify long segments split into overlapping chunks with sequential UIDs."""
    long_text = " ".join(f"Sentence {i} explains DocuMind retrieval." for i in range(60))
    segments = [
        ExtractedSegment(text=long_text, page_number=2, section_label=None),
        ExtractedSegment(text="Short trailing page text.", page_number=3, section_label=None),
    ]

    chunks = chunk_segments("doc-123", segments, target_chars=400, overlap_chars=80)
    assert len(chunks) >= 3
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))
    assert all(c.chunk_uid == f"doc-123:{c.chunk_index}" for c in chunks)
    assert chunks[0].page_number == 2
    assert chunks[-1].page_number == 3
    # Verify overlap exists between consecutive chunks from the same segment
    tail_words = chunks[0].content.split()[-3:]
    assert any(word in chunks[1].content for word in tail_words)


def test_chunk_segments_preserves_section_labels_and_skips_blank() -> None:
    """Verify section labels survive chunking and whitespace segments are ignored."""
    segments = [
        ExtractedSegment(text="   ", page_number=None, section_label="Empty"),
        ExtractedSegment(text="Important content.", page_number=None, section_label="Summary"),
    ]
    chunks = chunk_segments("doc-abc", segments)
    assert len(chunks) == 1
    assert chunks[0].chunk_uid == "doc-abc:0"
    assert chunks[0].section_label == "Summary"
