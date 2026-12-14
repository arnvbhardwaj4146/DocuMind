---

description: "Implementation task list for DocuMind Baseline MVP"
---

# Tasks: DocuMind Baseline MVP

**Input**: Design documents from `/specs/001-documind-mvp/`

**Prerequisites**: [plan.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/plan.md), [spec.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/spec.md), [research.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/research.md), [data-model.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/data-model.md), [api-contracts.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/contracts/api-contracts.md), [ai-service-contract.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/contracts/ai-service-contract.md)

**Tests**: Unit, integration, and frontend smoke tests are REQUIRED per [constitution.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/.specify/memory/constitution.md) Principle VI and are organized alongside each user story using offline mocks (`MockAIService`).

**Organization**: Tasks are grouped by phase and user story (`US1`–`US4`) so each story is independently implementable and testable.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: Maps user story tasks to `spec.md` (`[US1]`, `[US2]`, `[US3]`, `[US4]`)
- All descriptions include exact file paths and a verification step

---

## Phase 1: Setup (Project Initialization & Development Environment)

**Purpose**: Initialize repository directories, environment configuration, dependency manifests, and linting/testing toolchains.

- [X] T001 Create project directory structure (`backend/`, `backend/core/`, `backend/api/`, `backend/schemas/`, `backend/services/`, `backend/ai/`, `backend/db/`, `backend/tests/unit/`, `backend/tests/integration/`, `backend/data/`, `backend/uploads/`, `frontend/src/`) per `plan.md`; verify all directories exist
- [X] T002 Create `.gitignore` and `.env.example` at repository root excluding `.env`, `.venv/`, `node_modules/`, `backend/data/`, and `backend/uploads/` while documenting `AI_PROVIDER`, `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`, `AI_TIMEOUT_SECONDS`, `DATABASE_PATH`, `UPLOAD_DIR`, `MAX_UPLOAD_BYTES`, and `CORS_ORIGINS`; verify `git status` does not track runtime or secret paths
- [X] T003 [P] Create `backend/requirements.txt` (`fastapi`, `pydantic`, `uvicorn`, `pypdf`, `python-docx`, `httpx`, `python-multipart`, `pytest`, `ruff`) and `pyproject.toml` Ruff/Pytest settings; verify `pip install -r backend/requirements.txt` succeeds in `.venv`
- [X] T004 [P] Initialize React 18 + TypeScript + Vite workspace in `frontend/package.json`, `frontend/tsconfig.json`, `frontend/index.html`, and `frontend/vite.config.ts` with `/api` dev proxy to `http://localhost:8000` and Vitest config; verify `npm install` and `npm run build` succeed
- [X] T005 [P] Configure ESLint and React Testing Library setup in `frontend/eslint.config.js` and `frontend/src/setupTests.ts`; verify `npm run lint` runs with zero config errors
- [X] T006 [P] Create shared pytest fixtures (isolated temp SQLite DB, temp upload directory, FastAPI `TestClient`, `MockAIService` dependency override) in `backend/tests/conftest.py`; verify `pytest --collect-only` exits cleanly

**Checkpoint**: Both `backend/` and `frontend/` toolchains initialize, build, and lint cleanly.

---

## Phase 2: Foundational (Backend Foundation, Database, AI Abstraction & Frontend Base)

**Purpose**: Establish shared core infrastructure required before any user story can be implemented.

**⚠️ CRITICAL**: No user story work (`Phase 3`+) may begin until this phase is complete.

- [X] T007 Implement environment settings loader (`AI_*`, `DATABASE_PATH`, `UPLOAD_DIR`, `MAX_UPLOAD_BYTES=10485760`, `CORS_ORIGINS`) in `backend/core/config.py`, allowing empty `AI_API_KEY` at startup and rejecting `MAX_UPLOAD_BYTES <= 0` or `> 10485760` (fixed 10 MB ceiling aligned with `data-model.md` `documents.file_size_bytes`); verify startup validation rejects `MAX_UPLOAD_BYTES > 10485760` and allows empty `AI_API_KEY`
- [X] T008 [P] Implement domain exception classes (`DocuMindError`, `ValidationError`, `UnsupportedFileTypeError`, `FileTooLargeError`, `CorruptedFileError`, `NotFoundError`, `DocumentNotReadyError`, `AINotConfiguredError`, `AIProviderError`, `AITimeoutError`) in `backend/core/exceptions.py`; verify each exception carries HTTP status (`502` for `AINotConfiguredError` / `AIProviderError`) and `error_code` matching `contracts/api-contracts.md`
- [X] T009 [P] Define shared Pydantic v2 response schemas (`ErrorResponse`, `HealthResponse`) in `backend/schemas/common.py`; verify serialization matches `contracts/api-contracts.md`
- [X] T010 Create SQLite schema DDL (`documents`, `document_chunks`, `chunks_fts` virtual table, `AFTER INSERT/DELETE/UPDATE` FTS5 triggers, `document_summaries`, indexes) in `backend/db/schema.sql` enforcing all `data-model.md` constraints for `documents.id`, `documents.display_name`, `documents.stored_filename`, `documents.file_type`, `documents.file_size_bytes`, `documents.status`, `documents.status_message`, `documents.page_count`, `documents.char_count`, `documents.uploaded_at`, `document_chunks.id`, `document_chunks.chunk_uid`, `document_chunks.document_id`, `document_chunks.chunk_index`, `document_chunks.page_number`, `document_chunks.section_label`, `document_chunks.content`, `document_summaries.document_id`, `document_summaries.summary_text`, `document_summaries.model_name`, and `document_summaries.generated_at`; verify DDL executes cleanly in SQLite with FTS5 enabled
- [X] T011 Implement SQLite connection management (`PRAGMA foreign_keys = ON;`), runtime directory creation, and idempotent schema initialization in `backend/db/database.py`; verify foreign keys and `chunks_fts` triggers work on startup
- [X] T012 [P] Define replaceable `AIService` Protocol and DTOs (`ChunkInput`, `AISummaryOutput`, `AIQAOutput`) in `backend/ai/base.py` per `contracts/ai-service-contract.md`; verify protocol signatures and type hints are complete
- [X] T013 [P] Implement prompt templates with `<document_context>` untrusted-data delimiters, `chunk_uid` attribution, and structured JSON output rules in `backend/ai/prompts.py` per `contracts/ai-service-contract.md`; verify prompts instruct strict grounding and anti-injection handling
- [X] T014 Implement `OpenAICompatibleAIService` (using `httpx.AsyncClient` and `AI_TIMEOUT_SECONDS=30`) in `backend/ai/openai_compatible.py`, deterministic `MockAIService` in `backend/ai/mock_ai.py`, and `get_ai_service()` factory in `backend/ai/factory.py` per `contracts/ai-service-contract.md`, returning an unconfigured guard that raises `AINotConfiguredError` (`502 AI_NOT_CONFIGURED`) only when AI operations are invoked without `AI_API_KEY`; verify backend starts cleanly with empty `AI_API_KEY` and timeout/error paths raise `AITimeoutError`/`AIProviderError` without leaking secrets
- [X] T015 Implement FastAPI app factory, CORS middleware, lifespan DB bootstrap, global JSON exception handlers (`ErrorResponse` with zero stack traces), DI providers in `backend/api/dependencies.py`, `backend/main.py`, and `GET /api/health` in `backend/api/routes_health.py`; verify `GET /api/health` returns `200` with `ai_configured: false` when `AI_API_KEY` is empty and `ai_configured: true` when set
- [X] T016 [P] Define TypeScript API DTO interfaces (`frontend/src/types/api.ts`), typed `fetch` wrapper with normalized error parsing (`frontend/src/services/apiClient.ts`), reusable `ErrorBanner` (`frontend/src/components/ErrorBanner.tsx`), and base responsive CSS tokens (`frontend/src/styles/app.css`); verify `npx tsc --noEmit` passes with zero errors

**Checkpoint**: Foundation complete — backend boots cleanly, SQLite/FTS5 initializes, `AIService` is swappable, and frontend base types compile.

---

## Phase 3: User Story 1 - Upload, Validate, Sort, Filter, and Delete Documents in Library (Priority: P1) 🎯 MVP

**Goal**: Enable uploading `.pdf`, `.docx`, `.txt`, and `.md` files (`<= 10 MB`), validating types/signatures/sizes, extracting and chunking text into SQLite, and managing the document library (list, sort/filter by date/type/name, delete).

**Independent Test**: Upload valid `.pdf`, `.docx`, `.txt`, and `.md` files plus oversized/unsupported/empty test files; sort and filter the library by date, file type, and name; delete a document and confirm DB + disk removal.

### Backend Schemas, Validation, Extraction & Chunking for US1

- [X] T017 [P] [US1] Define Pydantic v2 document schemas (`DocumentItem` with `has_summary: bool = False`, `DocumentListResponse`, `DocumentDetailResponse`, `SummaryMeta`, `DeleteDocumentResponse`) in `backend/schemas/document.py` aligned across `POST /api/documents` and `GET /api/documents` in `contracts/api-contracts.md` and `data-model.md` (`documents.id`, `documents.display_name`, `documents.file_type`, `documents.file_size_bytes`, `documents.status`, `documents.status_message`, `documents.page_count`, `documents.char_count`, `documents.uploaded_at`); verify `DocumentItem` matches both upload and list responses and invalid sort/filter enum values raise validation errors
- [X] T018 [P] [US1] Implement upload validation (non-empty `> 0` bytes, `<= 10 MB` cap, `{pdf, docx, txt, md}` extension allowlist, `%PDF-` / ZIP+`word/document.xml` / UTF-8 non-null-byte checks, path-traversal filename sanitization, UUID storage naming) in `backend/services/file_validator.py` per `data-model.md` (`documents.file_size_bytes`, `documents.file_type`, `documents.display_name`, `documents.stored_filename`); verify unit cases reject spoofed headers and `> 10 MB` payloads
- [X] T019 [P] [US1] Implement text extraction for `.pdf` (`pypdf` with encrypted-PDF error + `page_number`), `.docx` (`python-docx` paragraphs/tables + `section_label`), and `.txt`/`.md` (UTF-8 `utf-8-sig` + heading `section_label`) in `backend/services/text_extractor.py` per `data-model.md` (`documents.status`, `documents.status_message`, `documents.page_count`); verify blank/image-only PDFs return zero extracted text cleanly
- [X] T020 [P] [US1] Implement overlapping passage chunker (~800 chars, ~120 overlap, preserving `page_number` and `section_label`) in `backend/services/chunker.py` per `data-model.md` (`document_chunks.chunk_uid`, `document_chunks.chunk_index`, `document_chunks.page_number`, `document_chunks.section_label`, `document_chunks.content`); verify sequential non-negative `chunk_index` and stable `chunk_uid` generation

### Backend Persistence, Service & API for US1

- [X] T021 [US1] Implement SQLite repository methods (`create_document_with_chunks`, `list_documents` with whitelisted sort/filter by `uploaded_at`/`display_name`/`file_type` and `status`/`name_filter`, `get_document_detail`, `delete_document`) in `backend/db/repository.py`; verify transactions roll back on error and `chunks_fts` syncs on insert/delete
- [X] T022 [US1] Implement `DocumentService` orchestrating upload validation, disk write in `UPLOAD_DIR`, extraction, chunking, `ready`/`empty` status persistence, rollback disk cleanup on failure, library sort/filter, and cascade deletion + disk unlink in `backend/services/document_service.py` (reserving `status = 'error'` only for unexpected post-acceptance failures); verify corrupted/encrypted uploads raise `CorruptedFileError` (`400 CORRUPTED_FILE`) with **no database record created** and no orphan disk file
- [X] T023 [US1] Implement `POST /api/documents`, `GET /api/documents`, `GET /api/documents/{document_id}`, and `DELETE /api/documents/{document_id}` endpoints in `backend/api/routes_documents.py` per `contracts/api-contracts.md` and register router in `backend/main.py` (depends on `T015`); verify status codes (`201` with `has_summary: false`, `200`, `400`, `404`, `413`, `415`, `422`)

### Backend Tests & Frontend UI for US1

- [X] T024 [P] [US1] Write offline unit tests in `backend/tests/unit/test_file_validator.py`, `backend/tests/unit/test_text_extractor.py`, and `backend/tests/unit/test_chunker.py` covering all allowlisted formats, `10 MB` boundary, spoofed extensions, path traversal, encrypted/empty PDFs, and chunk overlap; verify `pytest backend/tests/unit` passes
- [X] T025 [US1] Write API integration tests in `backend/tests/integration/test_documents_api.py` covering valid `.pdf`/`.docx`/`.txt`/`.md` uploads (`has_summary: false`), `413`/`415`/`400 CORRUPTED_FILE` rejections confirming **no DB record or disk file** is persisted for rejected uploads, `empty` document recording, sort/filter combinations, detail view, cascade deletion + disk cleanup, and operation with empty `AI_API_KEY`; verify `pytest backend/tests/integration/test_documents_api.py` passes
- [X] T026 [P] [US1] Build `UploadDropzone` component (file picker + drag-and-drop, format/10 MB helper text, immediate `<= 200 ms` loading indicator, validation error banner) in `frontend/src/components/UploadDropzone.tsx`; verify no `dangerouslySetInnerHTML` usage
- [X] T027 [P] [US1] Build `DocumentLibrary` component (metadata list with status badges, sort/filter controls for date/type/name, document selection for summary/Q&A, delete button with confirmation, empty-library guidance; no tags or folders) in `frontend/src/components/DocumentLibrary.tsx`; verify keyboard navigation (`Tab`/`Enter`)

**Checkpoint**: User Story 1 works end-to-end as a standalone MVP increment — upload, validation, extraction, chunking, library sort/filter, and delete are all verified.

---

## Phase 4: User Story 2 - Keyword Search Across Uploaded Documents (Priority: P2)

**Goal**: Enable fast keyword search across extracted text of all `ready` documents with ranked document results and safe plain-text contextual snippets.

**Independent Test**: Upload multiple documents with distinct terms, search for single-doc and multi-doc terms (`< 2s`), search for missing terms (empty-results state), and clear search to restore library view.

- [X] T028 [P] [US2] Define Pydantic v2 search schemas (`MatchOffset`, `SearchSnippet` with `match_offsets` and `matched_terms`, `SearchResultItem`, `SearchResponse`) in `backend/schemas/search.py` per `contracts/api-contracts.md`; verify `q` (`1..1000` trimmed chars), `limit` (`1..50`), and offset bounds (`0 <= start < end`)
- [X] T029 [US2] Implement parameterized SQLite FTS5 keyword search query (`chunks_fts` joined with `documents WHERE status = 'ready'`, BM25 rank ordering) in `backend/db/repository.py` (sequential edit after `T021`); verify searches ignore `empty`/`error` documents
- [X] T030 [US2] Implement `SearchService` (FTS5 query token sanitization stripping operators/punctuation, blank-query rejection, grouping top 3 plain-text snippets per document with computed `match_offsets` `[start, end)` ranges and `matched_terms`) in `backend/services/search_service.py`; verify snippets exclude raw HTML tags and `match_offsets` map cleanly to `snippet` substrings
- [X] T031 [US2] Implement `GET /api/search` endpoint in `backend/api/routes_search.py` per `contracts/api-contracts.md` and register router in `backend/main.py` (sequential edit after `T023` or `T015`); verify `200`, `400`, and `422` responses
- [X] T032 [P] [US2] Write unit tests for FTS5 query sanitization, `match_offsets`, and snippet formatting in `backend/tests/unit/test_search_service.py` and integration tests for `GET /api/search` in `backend/tests/integration/test_search_api.py` (also confirming search works with empty `AI_API_KEY`); verify ranking, offset accuracy, empty results, and deleted-doc exclusion
- [X] T033 [P] [US2] Build `SearchPanel` component (keyword input, `Enter` submit, clear button, `<= 200 ms` loading feedback, safe highlighting by slicing plain-text `snippet` via `match_offsets` into ordinary text nodes and `<mark>` elements with `dangerouslySetInnerHTML` strictly prohibited, empty-results guidance) in `frontend/src/components/SearchPanel.tsx`; verify clicking a search result selects that document and zero `dangerouslySetInnerHTML` is used

**Checkpoint**: User Stories 1 and 2 work independently — full-text keyword search returns ranked documents and snippets in under 2 seconds.

---

## Phase 5: User Story 3 - Ask Natural-Language Questions on a Selected Document with Cited Answers (Priority: P3)

**Goal**: Allow users to select a single `ready` document, ask natural-language questions scoped strictly to that document, and receive grounded answers with verified source citations or an explicit insufficient-information notice.

**Independent Test**: Verify Q&A prompts for document selection when none is selected; select Document A, ask an answerable question (verify grounded answer + citations from Document A), ask a question answerable only in Document B (verify insufficient-information notice and zero cross-document leakage).

- [X] T034 [P] [US3] Define Pydantic v2 Q&A schemas (`QARequest`, `SourceReference`, `QAResponse`) in `backend/schemas/ai.py` per `contracts/api-contracts.md` and `data-model.md` (`QAResult.document_id`, `QAResult.document_name`, `QAResult.question`, `QAResult.answer`, `QAResult.sufficient_information`, `QAResult.citations`, `SourceReference.document_id`, `SourceReference.document_name`, `SourceReference.chunk_uid`, `SourceReference.chunk_index`, `SourceReference.page_number`, `SourceReference.section_label`, `SourceReference.excerpt`); verify `1..1000`-char question bounds
- [X] T035 [US3] Add single-document passage retrieval (`search_document_chunks_fts` filtered by `document_id`, `get_chunks_by_document`, `get_chunks_by_uids`) to `backend/db/repository.py` (sequential edit after `T021` and `T029`); verify queries never return chunks from other documents
- [X] T036 [US3] Implement single-document Q&A orchestration in `backend/services/qa_service.py` (document existence & `ready` status check, FTS5 + Python term-overlap fallback retrieval of top 6 chunks, pre-AI insufficient-evidence gate, `AIService.answer_question()` call, server-side verification of `cited_chunk_uids` against retrieved chunks, and deterministic insufficient-information fallback); verify hallucinated or empty `cited_chunk_uids` yield `sufficient_information=False`
- [X] T037 [US3] Implement `POST /api/documents/{document_id}/qa` endpoint in `backend/api/routes_ai.py` per `contracts/api-contracts.md` and register router in `backend/main.py` (sequential edit after `T031`); verify `200`, `400`, `404`, `422`, `502` (`AI_NOT_CONFIGURED` / `AI_PROVIDER_ERROR`), and `504` responses
- [X] T038 [P] [US3] Write unit tests for single-document retrieval, citation hydration, hallucinated-`chunk_uid` rejection, and insufficient-information fallback in `backend/tests/unit/test_qa_service.py`; verify offline pass via `MockAIService`
- [X] T039 [US3] Write integration tests for `POST /api/documents/{document_id}/qa` in `backend/tests/integration/test_ai_api.py` covering grounded citations, strict single-document isolation (Doc B content ignored when Doc A selected), non-ready/missing doc (`400`/`404`), missing `AI_API_KEY` (`502 AI_NOT_CONFIGURED`), `AITimeoutError` (`504`), and `AIProviderError` (`502`); verify no stack traces or secrets in error payloads
- [X] T040 [P] [US3] Build `QAPanel` component (explicit prompt requiring document selection when none is selected, question input + `Enter` submit, `<= 200 ms` loading feedback, answer + structured citation cards with document/page/section/excerpt, insufficient-info banner, retry button preserving user question on error) in `frontend/src/components/QAPanel.tsx`; verify accessible form labels and keyboard submission

**Checkpoint**: User Story 3 is independently functional — single-document Q&A provides verified citations and refuses ungrounded answers.

---

## Phase 6: User Story 4 - Generate AI Document Summaries (Priority: P4)

**Goal**: Allow users to generate, view, cache, and optionally refresh AI-powered summaries grounded strictly in a selected `ready` document.

**Independent Test**: Select a `ready` document, click "Generate Summary", verify grounded summary renders within 30s and persists on revisit without redundant AI calls; verify retry UI on simulated provider failure.

- [X] T041 [P] [US4] Add Pydantic v2 summary schemas (`SummaryRequest`, `SummaryResponse`) in `backend/schemas/ai.py` per `contracts/api-contracts.md` and `data-model.md` (`document_summaries.document_id`, `document_summaries.summary_text`, `document_summaries.model_name`, `document_summaries.generated_at`); verify `force_refresh` defaults to `False`
- [X] T042 [US4] Add `get_summary` and `upsert_summary` repository methods in `backend/db/repository.py` (sequential edit after `T035`); verify `upsert_summary` replaces existing summary cleanly when `force_refresh=True`
- [X] T043 [US4] Extend `backend/services/qa_service.py` (sequential edit after `T036`) with `generate_or_get_summary()` (readiness check, cached lookup unless `force_refresh`, bounded 12,000-char representative chunk sampling for long documents, `AIService.summarize_document()` call, SQLite persistence); verify cached summary returns `cached=True` without invoking `AIService`
- [X] T044 [US4] Implement `POST /api/documents/{document_id}/summary` endpoint in `backend/api/routes_ai.py` (sequential edit after `T037`) per `contracts/api-contracts.md`; verify `200`, `400`, `404`, `502` (`AI_NOT_CONFIGURED` / `AI_PROVIDER_ERROR`), and `504` responses
- [X] T045 [US4] Add summary caching, long-document sampling, and `502 AI_NOT_CONFIGURED` / error-mapping unit tests to `backend/tests/unit/test_qa_service.py` (depends on `T038`) and integration tests for `POST /api/documents/{document_id}/summary` to `backend/tests/integration/test_ai_api.py` (depends on `T039`); verify offline execution passes
- [X] T046 [P] [US4] Build `SummaryPanel` component (displays cached summary on document selection, "Generate Summary" / "Refresh Summary" actions, `<= 200 ms` loading indicator, retry banner on error, disabled state for `empty`/`error` documents) in `frontend/src/components/SummaryPanel.tsx`; verify cached summary displays without re-requesting generation

**Checkpoint**: All four user stories (`US1`–`US4`) are independently complete and tested.

---

## Phase 7: Polish, Cross-Cutting UX, Security Checks & Documentation

**Purpose**: Integrate the full workspace UI, verify responsive layout and accessibility, audit security and constitution rules, and validate end-to-end documentation.

- [X] T047 Assemble the single-workspace layout integrating `UploadDropzone`, `DocumentLibrary`, `SearchPanel`, `SummaryPanel`, and `QAPanel` in `frontend/src/App.tsx` and finalize responsive CSS (`375px` mobile and `>= 1024px` desktop) in `frontend/src/styles/app.css`; verify `<= 3` primary views/steps and zero horizontal overflow at `375px` and `1280px`
- [X] T048 [P] Write Vitest + React Testing Library smoke tests covering upload validation feedback, sort/filter controls, keyword search, unselected-document Q&A prompt, cited answer rendering, summary generation, and retry banner in `frontend/src/__tests__/App.test.tsx`; verify `npm test` passes offline
- [X] T049 [P] Create root `README.md` with project overview, layered architecture summary, `.env` configuration steps, backend/frontend run commands, and test commands aligned with `specs/001-documind-mvp/quickstart.md`; verify all documented paths and commands match the repository
- [X] T050 Audit codebase for constitution and security compliance (no hardcoded API keys, `.gitignore` excludes `.env`/`backend/data/`/`backend/uploads/`, zero `dangerouslySetInnerHTML`, `ruff check backend`, `npm run lint`, module/function size review); verify zero lint or security policy failures
- [X] T051 Run full offline test suite (`pytest backend/tests -v` verifying `< 15s` runtime and `cd frontend && npm test`) and execute the manual acceptance checklist in `specs/001-documind-mvp/quickstart.md` (`SC-001`–`SC-007`); verify all acceptance criteria pass

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — starts immediately.
- **Phase 2 (Foundational)**: Depends on Phase 1 — **BLOCKS** all user stories (`US1`–`US4`).
- **Phase 3 (`US1` - P1)**: Depends on Phase 2 — delivers core upload, extraction, chunking, and library MVP.
- **Phase 4 (`US2` - P2)**: Depends on Phase 2 and `US1` repository/document tables (`T021`) so `chunks_fts` is populated with `ready` documents.
- **Phase 5 (`US3` - P3)**: Depends on Phase 2 and `US1` chunks (`T021`) — can execute in parallel with `US2` and `US4` once `T021` is complete.
- **Phase 6 (`US4` - P4)**: Depends on Phase 2 and `US1` chunks (`T021`) — can execute in parallel with `US2` and `US3` once `T021` is complete.
- **Phase 7 (Polish & E2E)**: Depends on completion of `US1`–`US4` components (`T026`, `T027`, `T033`, `T040`, `T046`).

### Parallel Opportunities & Shared-File Sequencing

- **Phase 1**: `T003`, `T004`, `T005`, `T006` run in parallel after `T001`–`T002`.
- **Phase 2**: `T008`, `T009`, `T012`, `T013`, `T016` run in parallel while `T010` -> `T011` and `T014` -> `T015` progress sequentially.
- **Phase 3 (`US1`)**: `T017`, `T018`, `T019`, `T020`, `T024`, `T026`, `T027` touch independent files and can run in parallel before `T021` -> `T022` -> `T023` -> `T025`.
- **Cross-Story Parallelism**: After `T021` completes, independent schemas and frontend components for `US2` (`T028`, `T032`, `T033`), `US3` (`T034`, `T040`), and `US4` (`T041`, `T046`) can proceed in parallel.
- **Shared-File Sequencing (MUST NOT run concurrently on the same file)**:
  - `backend/db/repository.py`: `T021` -> `T029` -> `T035` -> `T042`
  - `backend/main.py`: `T015` -> `T023` -> `T031` -> `T037`
  - `backend/services/qa_service.py`: `T036` -> `T043`
  - `backend/api/routes_ai.py`: `T037` -> `T044`
  - Shared QA/AI test files (`test_qa_service.py`, `test_ai_api.py`): `T038` & `T039` -> `T045`
- **Phase 7**: `T048` and `T049` run in parallel alongside/after `T047`, followed by `T050` -> `T051`.

### Parallel Example: User Story 1 (`US1`)

```text
Parallel batch 1 (models, validator, extractor, chunker, frontend US1):
- T017: backend/schemas/document.py
- T018: backend/services/file_validator.py
- T019: backend/services/text_extractor.py
- T020: backend/services/chunker.py
- T026: frontend/src/components/UploadDropzone.tsx
- T027: frontend/src/components/DocumentLibrary.tsx

Sequential backend wiring + tests:
- T021 (repository) -> T022 (DocumentService) -> T023 (routes_documents.py) -> T025 (integration tests)
- T024 (unit tests) can run immediately after T018, T019, T020 complete
```

---

## Requirement Traceability Matrix

| Requirement | Covering Tasks |
|---|---|
| `FR-001` (File picker & drag-and-drop upload) | `T023`, `T026`, `T047` |
| `FR-002` (Validate `.pdf`/`.docx`/`.txt`/`.md`, `<= 10 MB`) | `T018`, `T022`, `T023`, `T024`, `T025` |
| `FR-003` (Sanitize filenames, preserve display name) | `T018`, `T024` |
| `FR-004` (Extract & persist text across restarts) | `T010`, `T011`, `T019`, `T020`, `T021`, `T022` |
| `FR-005` (Detect empty/corrupted/encrypted/image-only files) | `T019`, `T022`, `T024`, `T025` |
| `FR-006` (Display library metadata & readiness status) | `T017`, `T021`, `T023`, `T027` |
| `FR-007` (Sort/filter by date, type, name + delete; no tags/folders) | `T021`, `T022`, `T023`, `T025`, `T027` |
| `FR-008` (Keyword search + contextual snippets) | `T028`, `T029`, `T030`, `T031`, `T032`, `T033` |
| `FR-009` (Per-document AI summary + persistence) | `T012`–`T014`, `T041`–`T046` |
| `FR-010` (Require single selected ready document for Q&A) | `T035`, `T036`, `T037`, `T039`, `T040` |
| `FR-011` (Grounded answers + structured source citations) | `T013`, `T034`, `T036`, `T038`, `T039`, `T040` |
| `FR-012` (Explicit insufficient-information notice) | `T013`, `T036`, `T038`, `T039`, `T040` |
| `FR-013` (`<= 200 ms` visual loading feedback) | `T026`, `T033`, `T040`, `T046`, `T048` |
| `FR-014` (Human-readable errors + retry option) | `T008`, `T015`, `T016`, `T037`, `T040`, `T044`, `T046`, `T048` |
| `NFR-001`–`NFR-006` (UX, accessibility, perf/timeouts, persistence, security, 1-week MVP) | `T002`, `T007`, `T013`–`T016`, `T027`, `T030`, `T047`, `T050`, `T051` |

---

## Implementation Strategy

### MVP First (Phase 1 -> Phase 2 -> Phase 3 / `US1`)

1. Complete **Phase 1 (Setup)** and **Phase 2 (Foundational)** to lock in database schema, error handling, replaceable AI service, and frontend typing.
2. Complete **Phase 3 (`US1`)** and validate upload, validation, extraction, chunking, library sort/filter, and deletion independently.
3. Layer **Phase 4 (`US2` Search)**, **Phase 5 (`US3` Single-Doc Q&A)**, and **Phase 6 (`US4` Summaries)** incrementally, running each story's unit + integration tests at its checkpoint.
4. Finish with **Phase 7 (Polish, Vitest smoke suite, security audit, and `quickstart.md` validation)**.
