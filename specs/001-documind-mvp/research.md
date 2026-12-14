# Technical Research & Decisions: DocuMind Baseline MVP

**Feature**: `001-documind-mvp` | **Date**: 2026-12-13 | **Spec**: [spec.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/spec.md)

## Overview

This document resolves technical choices for the one-week DocuMind MVP while adhering strictly to [constitution.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/.specify/memory/constitution.md) (Principles I–VIII) and the clarified scope in [spec.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/spec.md).

---

## 1. Document Text Extraction Libraries

- **Decision**:
  - PDF (`.pdf`): `pypdf`
  - Word (`.docx`): `python-docx`
  - Plain Text & Markdown (`.txt`, `.md`): Python standard library UTF-8 decoding (`utf-8` / `utf-8-sig`) with binary/control-byte rejection
- **Rationale**:
  - `pypdf` is pure Python, installs cleanly on Windows/macOS/Linux without C compilers, handles encrypted-PDF detection (`reader.is_encrypted`), and extracts text page by page so each chunk preserves an exact `page_number` for source citations.
  - `python-docx` is the standard, lightweight library for `.docx` files and reads both paragraphs and tables cleanly while allowing section/paragraph tracking.
  - Plain-text and Markdown files need zero external parsers; reading with `utf-8-sig` handles BOM-prefixed files while rejecting null bytes or invalid byte sequences cleanly.
- **Alternatives Considered**:
  - `pymupdf` (`fitz`): Faster on complex PDFs, but heavier native dependency and AGPL licensing considerations; unnecessary when OCR is excluded from MVP.
  - `unstructured` / `apache-tika`: High dependency footprint and Java/system binary requirements unsuitable for a 7-day beginner-friendly setup.

---

## 2. File Type & Security Validation Strategy

- **Decision**: Multi-layer validation without native OS dependencies:
  1. **Size check**: Enforce a fixed `<= 10 MB` (`10,485,760` bytes) cap during upload read before saving to disk (`config.py` rejects `MAX_UPLOAD_BYTES > 10485760` at startup); reject oversized payloads with HTTP `413` and corrupted/encrypted files synchronously with HTTP `400 CORRUPTED_FILE` (zero DB record created).
  2. **Extension check**: Allowlist `.pdf`, `.docx`, `.txt`, `.md` (case-insensitive); reject others with HTTP `415`.
  3. **Signature / content verification**:
     - `.pdf`: Verify `%PDF-` header signature within the first 1024 bytes.
     - `.docx`: Verify ZIP signature (`PK\x03\x04`) and confirm `word/document.xml` exists inside the archive (reject legacy binary `.doc` files renamed to `.docx`).
     - `.txt` / `.md`: Reject files containing null bytes (`\x00`) or invalid UTF-8 byte sequences.
  4. **Filename & path safety**: Strip directory components (`Path(filename).name`), normalize display name safely, and store files under a generated UUID filename inside git-ignored `backend/uploads/` (`<uuid><ext>`).
- **Rationale**: Prevents spoofed extensions, path traversal (`../`), and legacy binary `.doc` crashes without requiring `libmagic` (which frequently fails to install on Windows).
- **Alternatives Considered**:
  - `python-magic`: Requires native `libmagic` DLLs on Windows, adding setup friction.
  - Extension-only checks: Easily bypassed by renaming executables or images.

---

## 3. Text Chunking & Keyword Retrieval Strategy

- **Decision**:
  - **Chunking**: Split extracted text into overlapping passage chunks targeting ~800 characters (~150–200 tokens) with ~120-character overlap, respecting page boundaries (`.pdf`) and paragraph/heading boundaries (`.docx`, `.md`, `.txt`). Store each chunk with `chunk_index`, `page_number` (nullable), and `section_label` (nullable).
  - **Keyword Search & Retrieval**: Use SQLite's built-in **FTS5** virtual table (`chunks_fts` using `unicode61` tokenizer) for library-wide keyword search and snippet highlighting, plus **single-document filtered FTS5 / Python term-overlap scoring** for Q&A retrieval.
- **Rationale**:
  - FTS5 is compiled into standard Python 3.11+ `sqlite3` on Windows and Unix, requires zero external vector databases or embedding API calls, runs searches in milliseconds for 50 documents, and natively supports BM25 ranking and match snippets.
  - Token-sanitized FTS5 queries (stripping FTS syntax operators so arbitrary user punctuation never causes SQL syntax errors) combined with a simple keyword-overlap fallback when FTS5 matches are sparse (e.g., stopword-heavy questions) provides high recall with minimal code.
- **Alternatives Considered**:
  - Vector database (Chroma, FAISS, Qdrant) + embedding API: Explicitly excluded by MVP constraints; adds latency, cost, and extra storage complexity.
  - Pure `LIKE '%keyword%'` SQL queries: Poor relevance ranking and no multi-term BM25 scoring.

---

## 4. Replaceable AI Service Abstraction & Insufficient-Information Guard

- **Decision**:
  - Define an abstract `AIService` interface (`typing.Protocol` or `abc.ABC`) in `backend/ai/base.py` exposing `summarize_document(...)` and `answer_question(...)`.
  - Provide a provider-agnostic `OpenAICompatibleAIService` implementation using `httpx.AsyncClient` (configured solely via `AI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`, and `AI_TIMEOUT_SECONDS=30`) plus a deterministic `MockAIService` for offline unit/integration testing.
  - Enforce a **two-stage insufficient-information safeguard**:
    1. **Retrieval gate**: If the selected document has no ready chunks or zero retrieved chunks pass a minimum keyword-match threshold (ignoring stopwords), return a deterministic insufficient-information response without calling the LLM.
    2. **LLM grounding contract**: Instruct the model with strict system-vs-document XML/delimiter separation (`<document_context>...</document_context>`), require explicit JSON/structured output containing `answer`, `sufficient_information` boolean, and cited `chunk_ids`, and validate that every returned `chunk_id` actually belongs to the selected document's retrieved chunks.
- **Rationale**: Keeps AI provider integration under ~120 lines, avoids vendor lock-in or hardcoded SDK assumptions, guarantees 30s timeouts, prevents prompt injection from overriding instructions, and catches hallucinated citations programmatically.
- **Alternatives Considered**:
  - LangChain / LlamaIndex frameworks: Heavy abstractions with rapid breaking changes; overkill for two straightforward prompt calls in a one-week MVP.
  - Unvalidated raw text LLM responses: Cannot reliably verify citations or enforce `sufficient_information` flags.

---

## 5. Summarization Strategy for Long Documents

- **Decision**:
  - Persist generated summaries in a `document_summaries` SQLite table so revisiting a document serves the cached summary immediately unless `force_refresh=true` is requested.
  - For documents fitting within the configured context budget (e.g., `<= 12,000` characters of extracted text), summarize directly in one AI call; for longer documents, summarize across sampled/grouped sections or bounded leading+representative chunks up to the configured input cap, clearly grounding every point in the document text.
- **Rationale**: Caching in SQLite satisfies `US4-AS2`, saves AI token cost and latency, and bounding input size prevents exceeding provider context limits or 30s timeouts on large 10 MB PDFs.
- **Alternatives Considered**:
  - Multi-stage map-reduce across dozens of LLM calls: Risks exceeding the 30-second timeout on large files in a synchronous MVP endpoint.

---

## 6. Frontend Stack & UI Architecture

- **Decision**: React 18 + TypeScript + Vite with modular CSS (CSS custom properties, flexbox/grid) and a clean single-workspace layout (Library sidebar/panel + Document Search bar + Document Detail panel with Summary and single-document Q&A tabs/sections).
- **Rationale**:
  - Matches Constitution Principle III (React + Vite) and Principle VII (1–3 views, zero horizontal scroll at `375px` and `>= 1024px`, `<= 200 ms` loading states).
  - Plain modular CSS avoids extra Tailwind/UI-kit configuration bugs during a 7-day sprint while keeping responsive breakpoints trivial to verify.
  - React renders all strings as escaped text nodes by default (never `dangerouslySetInnerHTML`), satisfying Principle IV's XSS/untrusted-text guard.
- **Alternatives Considered**:
  - Heavy component libraries (MUI, Ant Design): Large bundle overhead and styling overrides slow down simple responsive customization.

---

## 7. Testing & Quality Tooling

- **Decision**:
  - **Backend**: `pytest` + FastAPI `TestClient` + `ruff` (linting & formatting). All AI tests inject `MockAIService` via FastAPI dependency overrides so the entire suite runs offline in `< 15 seconds`.
  - **Frontend**: `eslint` + `vitest` + `@testing-library/react` for critical UI workflow smoke tests (mocking `fetch`), paired with a manual responsive/E2E checklist.
- **Rationale**: Directly fulfills Constitution Principle VI's measurable thresholds (100% validation/chunking/citation/fallback unit coverage, full endpoint integration coverage against temp SQLite, zero offline network calls).
- **Alternatives Considered**:
  - Live AI calls in automated tests: Flaky, slow, requires paid credentials in CI, and violates Principle VI's offline test speed requirement.
