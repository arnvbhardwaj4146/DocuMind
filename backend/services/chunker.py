"""Overlapping passage chunking preserving page and section locators."""

from dataclasses import dataclass

from backend.services.text_extractor import ExtractedSegment


@dataclass(frozen=True)
class ChunkRecord:
    """Ordered passage chunk ready for SQLite persistence and citation lookup."""

    chunk_uid: str
    chunk_index: int
    page_number: int | None
    section_label: str | None
    content: str


def _find_split_end(text: str, start: int, target_chars: int) -> int:
    """Choose a clean boundary near target_chars (paragraph, sentence, or space)."""
    hard_end = start + target_chars
    if hard_end >= len(text):
        return len(text)

    window = text[start:hard_end]
    min_cut = int(target_chars * 0.5)
    for sep in ("\n\n", "\n", ". ", " "):
        idx = window.rfind(sep)
        if idx >= min_cut:
            return start + idx + len(sep)
    return hard_end


def _split_segment_text(text: str, target_chars: int, overlap_chars: int) -> list[str]:
    """Split a single segment into overlapping non-empty text chunks."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= target_chars:
        return [cleaned]

    pieces: list[str] = []
    start = 0
    while start < len(cleaned):
        end = _find_split_end(cleaned, start, target_chars)
        piece = cleaned[start:end].strip()
        if piece:
            pieces.append(piece)
        if end >= len(cleaned):
            break
        next_start = max(start + 1, end - overlap_chars)
        start = next_start
    return pieces


def chunk_segments(
    document_id: str,
    segments: list[ExtractedSegment],
    target_chars: int = 800,
    overlap_chars: int = 120,
) -> list[ChunkRecord]:
    """Chunk extracted segments into indexed passages with stable chunk UIDs."""
    chunks: list[ChunkRecord] = []
    chunk_index = 0
    for segment in segments:
        for piece in _split_segment_text(segment.text, target_chars, overlap_chars):
            chunks.append(
                ChunkRecord(
                    chunk_uid=f"{document_id}:{chunk_index}",
                    chunk_index=chunk_index,
                    page_number=segment.page_number,
                    section_label=segment.section_label,
                    content=piece,
                )
            )
            chunk_index += 1
    return chunks
