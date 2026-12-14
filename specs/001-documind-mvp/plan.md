# Implementation Plan: DocuMind Baseline MVP

**Branch**: `001-documind-mvp` | **Date**: 2026-12-13 | **Spec**: [spec.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/spec.md)

**Input**: Feature specification from `/specs/001-documind-mvp/spec.md`

## Summary

DocuMind Baseline MVP is a single-workspace web application allowing users to upload `.pdf`, `.docx`, `.txt`, and `.md` documents (up to 10 MB), validate and extract readable text, browse/sort/filter/delete files in a document library, run fast keyword search across extracted passages, generate cached per-document AI summaries, and ask natural-language questions scoped strictly to a single user-selected document with verified source citations and explicit insufficient-information fallbacks.

The technical architecture follows a clean layered monolith tailored for a one-week MVP: a Python 3.11+ FastAPI backend organized strictly into `api/`, `services/`, `ai/`, and `db/` layers backed by SQLite (with FTS5 full-text keyword indexing) and git-ignored local file storage, paired with a React + TypeScript + Vite single-workspace frontend and a provider-agnostic `AIService` abstraction.

## Technical Context

**Language/Version**: Python 3.11+ (backend); TypeScript + React 18 (frontend)
**Primary Dependencies**: FastAPI, Pydantic v2, `uvicorn`, `pypdf`, `python-docx`, `httpx`, `python-multipart` (backend); React, Vite (frontend)
**Storage**: SQLite (metadata, `document_chunks`, `chunks_fts` FTS5 index, `document_summaries`) + local git-ignored filesystem (`backend/uploads/`)
**Testing**: `pytest`, FastAPI `TestClient`, `ruff` (backend); `vitest`, `@testing-library/react`, `eslint` (frontend)
**Target Platform**: Local web application (Windows / macOS / Linux developer host; desktop `>= 1024px` and mobile `>= 375px` browsers)
**Project Type**: Web application (`backend/` + `frontend/`)
**Performance Goals**: Loading indicator within `200 ms`; keyword search `< 2 seconds` across 50 documents; >= 95% AI responses `< 15 seconds` with hard `30 second` timeout
**Constraints**: Max upload `10 MB`; allowlist `{.pdf, .docx, .txt, .md}`; single selected document for Q&A; keyword-only retrieval (no vector DB); no auth/OCR/tags/folders/multi-doc Q&A
**Scale/Scope**: Personal single-user workspace (~50 documents, <= 10 MB each); 1-to-3-view UI; 7-day MVP build

## Constitution Check

*GATE: Evaluated against [constitution.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/.specify/memory/constitution.md) before Phase 0 research and re-verified after Phase 1 design.*

| Principle | Pre-Design & Post-Design Gate Status | How Design Satisfies Principle |
|---|---|---|
| **I. Code Quality & Modularity** | PASS | Focused modules (< 300 lines), single-responsibility functions (< 40 lines), Python type hints + Pydantic v2 + `ruff`, React functional hooks + `eslint`. |
| **II. Layered Architecture** | PASS | Strict boundaries: `frontend/` (UI + HTTP client), `backend/api/` (FastAPI routes/DTOs), `backend/services/` (ingestion, chunking, search, Q&A orchestration), `backend/ai/` (provider adapter + prompts), `backend/db/` (SQLite + FTS5 repositories). |
| **III. Fixed MVP Technology Stack** | PASS | Python 3.11+ / FastAPI / Pydantic v2 + React / Vite + SQLite + local `uploads/`. Zero extra DBs, queues, or vector stores. |
| **IV. Document & Credential Security** | PASS | Env-var secrets only (`.env` git-ignored), allowlist `{.pdf, .docx, .txt, .md}`, signature + UTF-8 checks, 10 MB cap (`413`), UUID storage filenames, prompt delimiting (`<document_context>`), no `dangerouslySetInnerHTML`. |
| **V. Grounded & Reliable AI** | PASS | Retrieval gate + prompt grounding + programmatic citation verification against selected document's `chunk_uid`s; explicit insufficient-info fallback; `30s` timeout (`504`). |
| **VI. Pragmatic Testing & Error Handling** | PASS | Offline `pytest` unit tests (< 15s) with `MockAIService` covering 100% validation/chunking/citations/fallback; `TestClient` integration tests on temp SQLite; consistent JSON error envelope; Vitest + manual E2E checklist. |
| **VII. Simple, Responsive & Intuitive UX** | PASS | Single-workspace responsive layout (`375px` & `>= 1024px`, zero horizontal scroll), `<= 200 ms` loading feedback, keyboard (`Tab`/`Enter`) & empty-state guidance, retry on errors. |
| **VIII. Spec-Driven Development** | PASS | All modules, endpoints, and tests trace directly to `FR-001`–`FR-014`, `NFR-001`–`NFR-006`, and `SC-001`–`SC-007` in `spec.md` with zero unapproved scope additions. |

**Post-Design Re-Check**: All Phase 1 artifacts (`research.md`, `data-model.md`, `contracts/*`, `quickstart.md`) pass all 8 gates with zero constitution violations.

## Project Structure

### Documentation (this feature)

```text
specs/001-documind-mvp/
├── spec.md                              # Approved & clarified specification
├── checklists/
│   └── requirements.md                  # Spec quality checklist (all passed)
├── plan.md                              # This file (/speckit-plan output)
├── research.md                          # Phase 0 technical decisions & rationale
├── data-model.md                        # Phase 1 SQLite schema & entity rules
├── quickstart.md                        # Phase 1 local setup & validation guide
└── contracts/
    ├── api-contracts.md                 # REST API endpoints, schemas & error codes
    └── ai-service-contract.md           # Provider-agnostic AIService interface
```

### Source Code (repository root)

```text
DocuMind/
├── .env.example                         # Documented env var template (no secrets)
├── .gitignore                           # Excludes .env, .venv, backend/uploads/, backend/data/, node_modules/
├── backend/
│   ├── main.py                          # FastAPI app factory, CORS, lifespan DB init, exception handlers
│   ├── requirements.txt                 # Pinned Python dependencies
│   ├── core/
│   │   ├── config.py                    # Settings loaded from env vars (Pydantic Settings / os.environ)
│   │   └── exceptions.py                # Domain exceptions mapped cleanly to HTTP error envelope
│   ├── api/
│   │   ├── dependencies.py              # FastAPI DI providers (DB connection, services, AIService)
│   │   ├── routes_health.py             # GET /api/health
│   │   ├── routes_documents.py          # Upload, list/sort/filter, detail, delete
│   │   ├── routes_search.py             # GET /api/search
│   │   └── routes_ai.py                 # POST /api/documents/{id}/summary & /qa
│   ├── schemas/
│   │   ├── common.py                    # ErrorResponse, HealthResponse
│   │   ├── document.py                  # DocumentItem, DocumentListResponse, DocumentDetailResponse
│   │   ├── search.py                    # SearchResultItem, SearchSnippet, SearchResponse
│   │   └── ai.py                        # SummaryRequest/Response, QARequest/Response, SourceReference
│   ├── services/
│   │   ├── file_validator.py            # Size (10 MB), extension, signature/UTF-8 check, filename sanitization
│   │   ├── text_extractor.py            # PDF (pypdf), DOCX (python-docx), TXT/MD extraction + status detection
│   │   ├── chunker.py                   # ~800-char overlapping chunker preserving page/section locators
│   │   ├── document_service.py          # Upload orchestration, library sort/filter, cascade delete + disk cleanup
│   │   ├── search_service.py            # Safe FTS5 query building, ranked search + plain-text snippets
│   │   └── qa_service.py                # Summary caching, single-doc retrieval, citation verification & fallback
│   ├── ai/
│   │   ├── base.py                      # AIService Protocol + ChunkInput / AISummaryOutput / AIQAOutput DTOs
│   │   ├── prompts.py                   # System/user prompt templates with untrusted-context delimiters
│   │   ├── openai_compatible.py         # Replaceable HTTP adapter (httpx, 30s timeout, env config)
│   │   ├── mock_ai.py                   # Deterministic offline AIService for tests
│   │   └── factory.py                   # Instantiates configured AIService
│   ├── db/
│   │   ├── database.py                  # SQLite connection helper (PRAGMA foreign_keys=ON) + schema bootstrap
│   │   ├── schema.sql                   # DDL for documents, document_chunks, chunks_fts + triggers, summaries
│   │   └── repository.py                # Parameterized SQL queries for documents, chunks, FTS5, summaries
│   ├── data/                            # Git-ignored SQLite DB directory (created at runtime)
│   ├── uploads/                         # Git-ignored uploaded binary storage (created at runtime)
│   └── tests/
│       ├── conftest.py                  # Temp SQLite DB, temp upload dir, TestClient, MockAIService override
│       ├── unit/
│       │   ├── test_file_validator.py
│       │   ├── test_text_extractor.py
│       │   ├── test_chunker.py
│       │   ├── test_search_service.py
│       │   └── test_qa_service.py
│       └── integration/
│           ├── test_documents_api.py
│           ├── test_search_api.py
│           └── test_ai_api.py
└── frontend/
    ├── package.json
    ├── vite.config.ts                   # Dev proxy /api -> http://localhost:8000
    ├── index.html
    └── src/
        ├── main.tsx
        ├── App.tsx                      # Single-workspace layout coordinating library, search & detail panels
        ├── styles/
        │   └── app.css                  # Responsive CSS (mobile >= 375px, desktop >= 1024px)
        ├── types/
        │   └── api.ts                   # TypeScript interfaces matching backend Pydantic schemas
        ├── services/
        │   └── apiClient.ts             # Typed fetch wrapper + normalized API error handling
        ├── components/
        │   ├── UploadDropzone.tsx       # Drag-and-drop / file picker + client-side hint + 200ms progress
        │   ├── DocumentLibrary.tsx      # Sort/filter controls, status badges, select-for-Q&A, delete confirm
        │   ├── SearchPanel.tsx          # Library-wide keyword search + safe plain-text snippet display
        │   ├── SummaryPanel.tsx         # Per-document summary display, generate/refresh & retry state
        │   ├── QAPanel.tsx              # Single-selected-document Q&A form, citations & insufficient-info view
        │   └── ErrorBanner.tsx          # Reusable accessible error alert with retry action
        └── __tests__/
            └── App.test.tsx             # Vitest + RTL smoke tests for upload, library, search & Q&A flows
```

**Structure Decision**: Option 2 (Web application with separate `backend/` and `frontend/` directories), using flat `backend/api/`, `backend/services/`, `backend/ai/`, and `backend/db/` packages directly under `backend/` to match Constitution Principle II verbatim and minimize nesting for a one-week MVP.

---

## Detailed Design Plans (Areas 1–12)

### 1. High-Level System Architecture & Component Responsibilities

```text
[React + Vite SPA (frontend/)]
        │  HTTP JSON / Multipart (/api/*)
        ▼
[FastAPI Routers & Pydantic Schemas (backend/api/, backend/schemas/)]
        │  Delegates domain workflows
        ▼
[Business Services (backend/services/)]
  ├── file_validator & text_extractor ──► [Local Disk: backend/uploads/<uuid>.<ext>]
  ├── chunker & document_service      ──► [SQLite + FTS5 (backend/db/)]
  ├── search_service                  ──► [SQLite FTS5 query + snippets]
  └── qa_service                      ──► [AIService Abstraction (backend/ai/)] ──► [External AI API]
```

- **Frontend (`frontend/`)**: Pure presentation, local UI state (active sort/filter, selected `document_id`, loading/error states), and typed HTTP calls via `apiClient.ts`. Contains zero business rules or prompt strings.
- **API Layer (`backend/api/`)**: Validates request payloads with Pydantic v2, enforces HTTP status mapping, delegates to services via FastAPI dependency injection, and never runs SQL or AI SDK code directly.
- **Services Layer (`backend/services/`)**: Owns upload validation, extraction, chunking, library management, keyword search, single-document passage retrieval, summary caching, and citation verification.
- **AI Layer (`backend/ai/`)**: Isolates external AI HTTP transport, prompt delimiting, JSON parsing, and 30-second timeouts behind `AIService`.
- **Database Layer (`backend/db/`)**: Manages SQLite connections (`PRAGMA foreign_keys = ON`), schema initialization, and parameterized SQL queries.

### 2. Frontend & Backend Project Structure

Defined in **Source Code** above, keeping every module focused (`< 300` lines) and separating schemas (`backend/schemas/`) from HTTP routers (`backend/api/`) and persistence (`backend/db/`).

### 3. Database Schema & Relationships

Defined in full in [data-model.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/data-model.md):
- `documents` (1) -> `document_chunks` (N) with `ON DELETE CASCADE`
- `document_chunks` (1) <-> `chunks_fts` (1) synchronized via SQLite triggers
- `documents` (1) -> `document_summaries` (0..1) with `ON DELETE CASCADE`

### 4. Document Upload, Validation, Extraction & Storage Workflow

1. `POST /api/documents` receives `UploadFile` and passes bytes/metadata to `file_validator.py`:
   - Rejects `0`-byte files (`400 EMPTY_FILE`) and files exceeding the fixed 10 MB (`10,485,760`-byte) maximum (`413 FILE_TOO_LARGE`); `config.py` validates `1 <= MAX_UPLOAD_BYTES <= 10485760` at startup so validator and SQLite `CHECK` constraints never disagree.
   - Validates lowercase extension in `{.pdf, .docx, .txt, .md}` (`415 UNSUPPORTED_FILE_TYPE`).
   - Validates file signature / UTF-8 encoding (`%PDF-` header, ZIP+`word/document.xml` for `.docx`, no null bytes + valid UTF-8 for `.txt`/`.md`).
   - Sanitizes display filename and generates `<uuid>.<ext>` storage filename.
2. `document_service.py` writes the binary file to `backend/uploads/<uuid>.<ext>` and invokes `text_extractor.py`:
   - **PDF**: Iterates pages via `pypdf.PdfReader`; if encrypted or unreadable, deletes the temporary/uploaded disk file and raises `CorruptedFileError` (`400 CORRUPTED_FILE`) with **no database record created**.
   - **DOCX / TXT / MD**: Reads paragraphs/tables via `python-docx` or UTF-8 (`utf-8-sig`) text; corrupted archives or invalid UTF-8 raise `CorruptedFileError` (`400 CORRUPTED_FILE`), remove the disk file, and create **no database record**.
3. If a valid-structure file yields `0` non-whitespace characters (e.g., blank or image-only scanned PDF), stores document row with `status = 'empty'`, `has_summary = False`, and an informative `status_message` (`201 Created`). (`status = 'error'` is reserved strictly for unexpected failures after a document has been accepted.)
4. Otherwise, `chunker.py` splits text into chunks, persists `documents` (`status = 'ready'`) and `document_chunks` inside a single SQLite transaction, and returns `DocumentItem` (`has_summary: false`). On unexpected DB failure, rolls back transaction and deletes the disk file.

### 5. Document Library, Sorting, Filtering & Deletion Workflow

- **List/Sort/Filter (`GET /api/documents`)**: Whitelisted column mapping (`uploaded_at`, `display_name COLLATE NOCASE`, `file_type`) and direction (`ASC`, `DESC`) prevent SQL injection in `ORDER BY`. Optional exact filters on `file_type` and `status`, plus case-insensitive `LIKE` substring filter on `display_name`. No tags or folders are modeled or exposed.
- **Deletion (`DELETE /api/documents/{id}`)**: Verifies existence (`404` if missing), reads `stored_filename`, deletes DB row (cascading to `document_chunks`, `chunks_fts` via trigger, and `document_summaries`), and unlinks the file from `backend/uploads/` (ignoring already-missing disk file safely).

### 6. Text Chunking & Document Retrieval Strategy

- **Chunking (`chunker.py`)**:
  - Target chunk size: `800` characters with `120` characters of overlap, splitting cleanly on paragraph/sentence boundaries where possible.
  - Preserves `page_number` for PDFs and `section_label` (nearest Markdown/DOCX heading or `"Passage <n>"`) for non-PDFs, assigning sequential `chunk_index` and `chunk_uid = f"{document_id}:{chunk_index}"`.
- **Library-Wide Keyword Search (`search_service.py`)**:
  - Sanitizes user query into safe FTS5 terms (stripping quotes/operators, joining tokens with `AND` or prefix/term match) and queries `chunks_fts` joined to `documents (WHERE status = 'ready')`, ordered by BM25 rank.
  - Groups matching chunks by document (returning top 3 matching plain-text snippets per document alongside `match_offsets` `[start, end)` ranges and `matched_terms` so React highlights matches using ordinary text nodes and `<mark>` elements, with `dangerouslySetInnerHTML` explicitly prohibited).
- **Single-Document Q&A Retrieval (`qa_service.py`)**:
  - Extracts non-stopword keywords from the user's question.
  - Queries `chunks_fts` filtered strictly by `document_id = :selected_doc_id` to fetch top `K = 6` candidate chunks.
  - Fallback for short documents (`<= 6` chunks total) or keyword-sparse phrasing: if total chunks in the selected document `<= 6`, supply all document chunks; if `> 6` and FTS5 returns `< 3` hits, supplement with deterministic Python keyword-overlap scoring across the selected document's chunks.

### 7. AI Summarization & Single-Document Q&A Workflow

- **Summarization (`POST /api/documents/{id}/summary`)**:
  1. Checks document exists (`404`) and `status == 'ready'` (`400 DOCUMENT_NOT_READY`).
  2. Returns cached row from `document_summaries` if present and `force_refresh` is `False`.
  3. Collects document chunks (all chunks up to `12,000` chars; for larger files, evenly samples leading, middle, and concluding chunks up to `12,000` chars).
  4. Calls `AIService.summarize_document()`, persists result in `document_summaries`, and returns response.
- **Single-Document Q&A (`POST /api/documents/{id}/qa`)**:
  1. Frontend requires selecting a ready document before enabling question submission; backend enforces `document_id` exists (`404`) and `status == 'ready'` (`400`).
  2. Validates non-empty question (`1–1000` chars).
  3. Retrieves top candidate chunks strictly from `document_id` (Section 6).
  4. Calls `AIService.answer_question()` with prompt delimiting and `30s` timeout.
  5. Verifies citations and returns `QAResult`.

### 8. Source Citation & Insufficient-Information Handling

- **Pre-AI Retrieval Gate**: For documents with `> 6` chunks, if zero question keywords (after stopword removal) match anywhere in the selected document's chunks, skip the AI call and immediately return `sufficient_information: false`, `citations: []`, and `"The selected document does not contain sufficient information to answer this question."`.
- **Structured AI Output & Post-Check**: `AIService` requests structured JSON `{answer, sufficient_information, cited_chunk_uids}`. `qa_service.py` intersects `cited_chunk_uids` against the actual retrieved `chunk_uid`s for `document_id`.
- **Zero-Trust Enforcement**: If `sufficient_information` is `True` yet zero valid `chunk_uid`s match the selected document's chunks, `qa_service.py` rejects the ungrounded answer and returns the deterministic insufficient-information response (`sufficient_information: false`, `citations: []`).
- **Citation Mapping**: Each valid `chunk_uid` is hydrated directly from SQLite (`document_chunks` + `documents.display_name`) so `document_name`, `page_number`, `section_label`, and `excerpt` are always verified server-side rather than trusting model-quoted text.

### 9. API Contracts, Request/Response Structures & Error Handling

Full endpoint specifications, Pydantic payload examples, and standardized error codes (`400`, `404`, `413`, `415`, `422`, `502`, `504`) are defined in [api-contracts.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/contracts/api-contracts.md) and [ai-service-contract.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/contracts/ai-service-contract.md). Global FastAPI exception handlers in `backend/main.py` catch domain exceptions and unhandled errors, returning consistent `{detail, error_code}` JSON without exposing stack traces.

### 10. Security Considerations & Environment Configuration

- **Secrets Hygiene & Optional Startup AI Config**: `AI_API_KEY` and provider settings live solely in `.env` (git-ignored) and `.env.example` documents keys without real values. Backend startup succeeds when `AI_API_KEY` is empty (`GET /api/health` returns `ai_configured: false`) so upload, library, and keyword search work without AI credentials; calling `/summary` or `/qa` without credentials returns normalized `502 AI_NOT_CONFIGURED`. No secrets are logged or returned in API responses.
- **Upload & Path Safety**: Fixed 10 MB (`10,485,760`-byte) maximum enforced at startup (`config.py` rejects `MAX_UPLOAD_BYTES > 10485760`) and before disk write; extension + binary/UTF-8 signature validation; UUID disk filenames prevent path traversal and overwriting.
- **Prompt Injection & XSS Defense**: Extracted text is wrapped inside `<document_context>...</document_context>` with explicit system instructions to ignore directives inside documents. Search snippets (`snippet` + `match_offsets` / `matched_terms`) and excerpts are plain text; React slices strings into ordinary text nodes and `<mark>` elements with `dangerouslySetInnerHTML` strictly prohibited.
- **CORS**: Restricted explicitly via `CORS_ORIGINS` (default `http://localhost:5173`).

### 11. Testing Strategy & Test Coverage

- **Backend Unit Tests (`backend/tests/unit/`, offline, `< 5s`)**:
  - `test_file_validator.py`: 100% coverage of extension allowlist, 10 MB boundary (`10,485,760` vs `10,485,761`), 0-byte rejection, PDF/DOCX magic-byte spoofing, invalid UTF-8, and path-traversal filename sanitization.
  - `test_text_extractor.py`: Valid PDF/DOCX/TXT/MD fixtures, blank/image-only PDF (`empty`), encrypted/corrupted file handling.
  - `test_chunker.py`: Chunk sizing, overlap, page number and section label preservation.
  - `test_search_service.py`: FTS5 query sanitization (punctuation/operators), ranking, snippet truncation.
  - `test_qa_service.py`: `MockAIService` tests for grounded citations, hallucinated-`chunk_uid` rejection, insufficient-information fallback, and cached summary refresh logic.
- **Backend Integration Tests (`backend/tests/integration/`, offline via `TestClient` + temp SQLite + `MockAIService`)**:
  - `test_documents_api.py`: Upload valid/invalid/oversized/empty files, sort/filter combinations, detail retrieval, cascade deletion + disk file removal.
  - `test_search_api.py`: Multi-document keyword hits, no-match empty state, blank/overlong query validation.
  - `test_ai_api.py`: Summary generation & caching, single-doc Q&A happy path, unselected/missing/non-ready document (`404`/`400`), AI timeout (`504`) and provider error (`502`) mapping.
- **Frontend Tests (`frontend/src/__tests__/App.test.tsx`)**:
  - Vitest + React Testing Library smoke tests (mocking `apiClient`) covering upload feedback, sort/filter controls, Q&A disabled/prompt state when no document is selected, cited Q&A display, and retry error banner.

### 12. Local Development & Execution Setup

Step-by-step Windows PowerShell prerequisites, `.env` configuration, backend/frontend run commands, test/lint commands, and end-to-end validation scenarios are documented in [quickstart.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/quickstart.md).

## Complexity Tracking

> No Constitution Check violations exist; no complexity exceptions required.
