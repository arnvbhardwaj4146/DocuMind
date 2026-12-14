# Data Model & SQLite Schema: DocuMind Baseline MVP

**Feature**: `001-documind-mvp` | **Date**: 2026-12-13 | **Spec**: [spec.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/spec.md)

## Overview

DocuMind persists document metadata, extracted passage chunks, full-text search indexes, and cached per-document summaries in a single local SQLite database (`backend/data/documind.db` by default, configurable via `DATABASE_PATH`). Uploaded binary files reside in a git-ignored local directory (`backend/uploads/`) keyed by UUID.

Foreign key enforcement MUST be enabled on every SQLite connection (`PRAGMA foreign_keys = ON;`).

---

## Entity-Relationship Summary

```text
documents (1) ──────< (N) document_chunks (1) ────── (1) chunks_fts (FTS5)
    │
    └─────── (0..1) document_summaries
```

- Deleting a row from `documents` cascades (`ON DELETE CASCADE`) to `document_chunks` and `document_summaries`.
- SQLite triggers keep `chunks_fts` synchronized automatically when rows in `document_chunks` are inserted or deleted.
- **Question & Answer Result** and **Source Reference** are request/response domain objects returned dynamically per single-document Q&A query (and held in active frontend view state per selected document) rather than persisted in separate MVP tables.

---

## Tables & Schema Definition

### 1. `documents`

Stores uploaded document metadata, storage reference, and text-extraction readiness status.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `TEXT` | `PRIMARY KEY` (UUID v4 string) | Unique document identifier |
| `display_name` | `TEXT` | `NOT NULL` | Sanitized original filename shown to user |
| `stored_filename` | `TEXT` | `NOT NULL UNIQUE` | UUID-based filename on disk (`<uuid>.<ext>`) |
| `file_type` | `TEXT` | `NOT NULL CHECK (file_type IN ('pdf', 'docx', 'txt', 'md'))` | Normalized lowercase extension without dot |
| `file_size_bytes` | `INTEGER` | `NOT NULL CHECK (file_size_bytes > 0 AND file_size_bytes <= 10485760)` | Upload size in bytes (max 10 MB) |
| `status` | `TEXT` | `NOT NULL CHECK (status IN ('processing', 'ready', 'empty', 'error'))` | Extraction/readiness state (`error` reserved for unexpected post-acceptance failures) |
| `status_message` | `TEXT` | `NULL` | Human-readable explanation when `empty` or `error` |
| `page_count` | `INTEGER` | `NULL` | Page count for PDFs (if available) |
| `char_count` | `INTEGER` | `NOT NULL DEFAULT 0` | Total extracted characters across all chunks |
| `uploaded_at` | `TEXT` | `NOT NULL` (ISO-8601 UTC timestamp) | Creation/upload timestamp |

**Indexes**:
- `idx_documents_uploaded_at` on `documents(uploaded_at DESC)`
- `idx_documents_file_type` on `documents(file_type)`
- `idx_documents_display_name` on `documents(display_name COLLATE NOCASE)`

### 2. `document_chunks`

Stores ordered, searchable passage segments extracted from a `Document` along with location metadata for citations.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `INTEGER` | `PRIMARY KEY AUTOINCREMENT` | Internal rowid (also used as FTS5 `content_rowid`) |
| `chunk_uid` | `TEXT` | `NOT NULL UNIQUE` (e.g., `<doc_id>:<chunk_index>`) | Stable citation identifier passed to/from AI service |
| `document_id` | `TEXT` | `NOT NULL REFERENCES documents(id) ON DELETE CASCADE` | Owning document ID |
| `chunk_index` | `INTEGER` | `NOT NULL CHECK (chunk_index >= 0)` | 0-based sequential passage index within document |
| `page_number` | `INTEGER` | `NULL` | 1-based PDF page number (when source is PDF) |
| `section_label` | `TEXT` | `NULL` | Heading/section label (e.g., Markdown heading or paragraph range) |
| `content` | `TEXT` | `NOT NULL` | Extracted passage text (~800 chars target, ~120 overlap) |

**Indexes**:
- `idx_chunks_document_id_order` on `document_chunks(document_id, chunk_index)` (unique composite `(document_id, chunk_index)`)

### 3. `chunks_fts` (Virtual Table - SQLite FTS5)

Enables fast keyword search across the library (`FR-008`) and single-document passage retrieval (`FR-010`).

- **Definition**: External-content FTS5 table backed by `document_chunks`:
  - `content='document_chunks'`, `content_rowid='id'`
  - Indexed column: `content`
  - Unindexed auxiliary columns (for filtered queries): `document_id UNINDEXED`
  - Tokenizer: `unicode61`
- **Triggers**: `AFTER INSERT`, `AFTER DELETE`, and `AFTER UPDATE` triggers on `document_chunks` keep `chunks_fts` strictly synchronized.

### 4. `document_summaries`

Persists generated AI summaries per document so revisiting a document avoids redundant regeneration (`US4-AS2`).

| Column | Type | Constraints | Description |
|---|---|---|---|
| `document_id` | `TEXT` | `PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE` | Owning document ID (1-to-0..1 relationship) |
| `summary_text` | `TEXT` | `NOT NULL` | Grounded AI-generated summary |
| `model_name` | `TEXT` | `NULL` | Model identifier used for transparency/debugging |
| `generated_at` | `TEXT` | `NOT NULL` (ISO-8601 UTC timestamp) | Timestamp when summary was generated |

---

## Transient Domain Models (API & AI Layer)

These entities are defined as Pydantic v2 schemas rather than database tables:

- **`SourceReference`**:
  - `document_id: str`
  - `document_name: str`
  - `chunk_uid: str`
  - `chunk_index: int`
  - `page_number: int | None`
  - `section_label: str | None`
  - `excerpt: str` (short grounded passage snippet from `document_chunks.content`, truncated cleanly to ~200 chars)
- **`QAResult`**:
  - `document_id: str`
  - `document_name: str`
  - `question: str`
  - `answer: str`
  - `sufficient_information: bool`
  - `citations: list[SourceReference]` (non-empty when `sufficient_information=True`; empty `[]` when `sufficient_information=False`)

---

## Document Status State Transitions

```text
[Upload Validated & Extracted] ──► ready   (extracted text > 0 non-whitespace chars & >= 1 chunk)
        │
        ├──► empty                         (valid file format, but 0 extractable text / image-only PDF)
        │
        └──► (Rejected before DB insert: HTTP 400 CORRUPTED_FILE — corrupted archive, encrypted PDF, invalid encoding)

[Accepted Document] ──► error              (unexpected post-acceptance failure only)
```

- Corrupted, password-protected, or invalid-encoding uploads are rejected synchronously during upload (`HTTP 400 CORRUPTED_FILE`) with **no database record created** and any temporary file removed from disk.
- `status = 'error'` is reserved strictly for unexpected failures occurring after a document has been accepted into the library.
- Only documents with `status = 'ready'` are eligible for keyword snippet hits, AI summarization, and single-document Q&A.
- Documents in `empty` or `error` status remain visible in the library with their `status_message` so the user understands why processing produced no usable text and can delete them cleanly.
- Deleting any document (in any status) removes its database records (`CASCADE`) and deletes its stored file from `backend/uploads/` if present.

---

## Validation Rules Mapped from Specification

1. **File Size (`FR-002`)**: Fixed maximum of 10 MB (`10,485,760` bytes); `1 <= file_size_bytes <= 10485760` (0-byte empty uploads rejected with `400`; `> 10,485,760` bytes rejected with `413`). Startup configuration MUST reject `MAX_UPLOAD_BYTES` values `<= 0` or `> 10485760` so validator and SQLite `CHECK` constraints never disagree.
2. **File Format (`FR-002`)**: Extension in `{pdf, docx, txt, md}` AND binary signature/UTF-8 check passes (else rejected with `415` or `400`).
3. **Filename Sanitization (`FR-003`)**: Strip path prefixes, control characters, and trim to <= 255 chars; fallback to `"untitled.<ext>"` if empty after stripping.
4. **Query Bounds (`Edge Cases`)**: Search `q` and Q&A `question` must contain non-whitespace characters (`1 <= len(stripped) <= 1000`).
5. **Single-Document Q&A Gate (`FR-010`)**: `document_id` path parameter must exist and have `status == 'ready'`; otherwise reject with `404` (missing) or `400` (not ready).
6. **Citation Integrity (`FR-011`, `FR-012`)**: If `sufficient_information` is `True`, at least one `SourceReference` verified against the selected document's stored chunks MUST be attached; otherwise downgrade/return the insufficient-information fallback.
