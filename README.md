# DocuMind

**DocuMind** is a local-first, AI-powered intelligent document management system built with **FastAPI**, **SQLite (FTS5)**, and **React + TypeScript**. Users can upload PDF, Word (`.docx`), plain-text (`.txt`), and Markdown (`.md`) documents, manage and search their document library, open dedicated per-document workspaces, generate cached summaries, and ask grounded natural-language questions backed by verifiable passage citations.

---

## Key Features

- **Modern SaaS Workspace**: Responsive light-theme interface organized around **Home**, **My Documents**, **Document Workspace**, **AI Assistant**, and **Settings**, with adaptive layouts for desktop, tablet, and mobile screens.
- **Validated Document Upload**: Drag-and-drop and file-picker uploads for `.pdf`, `.docx`, `.txt`, and `.md` files up to **10 MB** (`10,485,760` bytes), with signature/UTF-8 validation, ZIP-bomb protection on DOCX archives, filename sanitization, and UUID-keyed local storage.
- **Document Library & Safe Deletion**: View uploaded files with format badges, size, upload timestamps, processing status (`ready`, `empty`, `error`), and saved-summary indicators; sort/filter by date, type, or name; and delete documents with full cleanup of SQLite records, chunks, FTS5 entries, summaries, and files on disk.
- **Full-Text Keyword Search**: Fast SQLite FTS5 (`unicode61`) keyword search with BM25 ranking across the library or scoped within an open Document Workspace, rendered with plain-text character-offset `<mark>` highlighting (no `dangerouslySetInnerHTML`).
- **AI Document Summarization**: Generate and cache per-document executive summaries persisted in SQLite (`document_summaries`), with refresh support and bounded chunk sampling (`<= 12,000` characters) for large documents.
- **Single-Document Conversational Q&A**: Ask natural-language questions scoped strictly to one user-selected `ready` document, receiving grounded answers with clickable/readable source citations (`document_name`, `page_number` / `section_label`, `chunk_index`, excerpt) or explicit insufficient-context guidance when the document does not contain the answer.
- **Non-Intrusive AI Status Handling**: Operates cleanly even when no AI API key is configured—uploads, document storage, library management, and keyword search remain fully functional while AI buttons clearly disable and direct users to **Settings**.

---

## Technology Stack

- **Backend**: Python `3.11+`, FastAPI, Pydantic v2, Uvicorn, `httpx`, `python-multipart`
- **Document Parsing**: `pypdf` (PDF), `python-docx` (DOCX), UTF-8 standard-library decoding (TXT / Markdown)
- **Database & Retrieval**: SQLite (`PRAGMA foreign_keys = ON`) with FTS5 virtual table (`chunks_fts`) and git-ignored local file storage (`backend/uploads/`)
- **Frontend**: React `18`, TypeScript, Vite, modular responsive CSS
- **AI Integration**: Replaceable `AIService` protocol (`OpenAICompatibleAIService` via `.env` at runtime; `MockAIService` for offline automated tests)
- **Testing & Quality**: `pytest`, FastAPI `TestClient`, `ruff`, `vitest`, `@testing-library/react`, `eslint`, `tsc`

---

## Architecture & Data Flow

### Project Structure

```text
DocuMind/
├── .env.example                   # Safe environment template (no secrets)
├── .gitignore                     # Excludes .env, .venv, node_modules, dist, DBs, uploads & runtime logs
├── Start-DocuMind.bat             # One-click Windows local launcher
├── Stop-DocuMind.bat              # Safe Windows shutdown script
├── pyproject.toml                 # Pytest & Ruff configuration
├── scripts/
│   └── documind-launcher.ps1      # Prerequisite checks, PID verification & local startup/stop logic
├── backend/
│   ├── main.py                    # FastAPI app factory, CORS, lifespan bootstrap & error handlers
│   ├── core/                      # Config validation (.env) & normalized domain exceptions
│   ├── api/                       # Health, document, search, and AI FastAPI routers
│   ├── schemas/                   # Pydantic v2 request/response contracts
│   ├── services/                  # File validation, extraction, chunking, library, FTS5 search & QA/summary
│   ├── ai/                        # AIService Protocol, prompts & OpenAI-compatible / mock adapters
│   ├── db/                        # SQLite schema.sql, connection bootstrap & repository
│   └── tests/                     # Unit and FastAPI integration tests
└── frontend/
    └── src/
        ├── App.tsx                # Navigation shell & workspace state coordination
        ├── components/            # Sidebar, HomePage, DocumentLibrary, DocumentWorkspace,
        │                          # AIAssistantPage, SettingsPage, UploadDropzone,
        │                          # SearchPanel, SummaryPanel, QAPanel, ErrorBanner
        ├── services/              # Typed fetch API client (apiClient.ts)
        ├── types/                 # TypeScript contracts mirroring backend schemas
        ├── styles/                # Light-theme SaaS stylesheet (app.css)
        └── __tests__/             # Vitest + React Testing Library test suites
```

### Data Flow

1. **Upload & Ingestion (`POST /api/documents`)**:
   `UploadDropzone` sends the file to FastAPI -> `file_validator` enforces size (`<= 10 MB`), extension, signature/UTF-8 encoding, and DOCX archive bounds (rejecting invalid/encrypted files synchronously without creating DB rows or disk artifacts) -> `text_extractor` extracts pages/sections -> `chunker` splits text into overlapping passages (`page_number` / `section_label`, `chunk_index`) -> SQLite persists `documents`, `document_chunks`, and `chunks_fts`, while raw bytes are stored under `backend/uploads/` by UUID.
2. **Library & Deletion (`GET /api/documents`, `GET /api/documents/{id}`, `DELETE /api/documents/{id}`)**:
   `My Documents` queries filtered/sorted metadata from SQLite; opening a document launches `DocumentWorkspace`; deleting a document removes SQLite rows (cascading chunks, FTS5 index entries, and cached summaries) and deletes the stored file on disk.
3. **Keyword Search (`GET /api/search`)**:
   Queries are sanitized into safe FTS5 tokens and matched against `chunks_fts` with BM25 ranking; the API returns snippets with exact `match_offsets`, which `SearchPanel` renders safely via React text nodes and `<mark>` tags.
4. **AI Summarization & Grounded Q&A (`POST /api/documents/{id}/summary`, `POST /api/documents/{id}/qa`)**:
   - **Summary**: Checks `document_summaries` cache first unless `force_refresh=true`; otherwise samples representative document chunks (`<= 12,000` chars) and invokes `AIService`, caching the summary in SQLite.
   - **Q&A**: Retrieves top-ranked passages strictly from the single selected `ready` document, builds a grounded prompt, parses citations returned by `AIService`, verifies every `chunk_uid` against the selected document's chunks, and returns verified `SourceReference` items or `sufficient_information: false`.

---

## Prerequisites

- **Windows 11 / 10** (or Windows PowerShell 5.1+ for the one-click `.bat` launchers)
- **Python** `3.11+`
- **Node.js** `18+` with `npm`
- **External AI Provider API Key** *(optional for installation, startup, upload, library management, and keyword search; required only for live AI summarization and Q&A)*

---

## Windows Local Setup & Usage

### 1. First-Time Installation

Clone the repository and install backend and frontend dependencies from the project root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt

cd frontend
npm install
cd ..
```

*(Optional)* Create your local `.env` from `.env.example`:

```powershell
Copy-Item .env.example .env
```

> **Note:** On first launch, `Start-DocuMind.bat` automatically copies `.env.example` to `.env` if `.env` does not already exist, and never overwrites an existing `.env`, `backend/data/`, or `backend/uploads/`.

### 2. One-Click Everyday Launch (`Start-DocuMind.bat` / `Stop-DocuMind.bat`)

- **Start DocuMind**: Double-click `Start-DocuMind.bat` (or a desktop shortcut pointing to it). The launcher checks prerequisites, binds FastAPI strictly to `127.0.0.1:8000` and Vite to `127.0.0.1:5173` (local loopback only, no public internet exposure), waits for `/api/health` readiness, and opens `http://localhost:5173` in your default browser.
- **Duplicate Launch Protection**: Running `Start-DocuMind.bat` while DocuMind is already active reuses the existing processes and opens the browser without starting duplicate servers.
- **Clean Shutdown**: Double-click `Stop-DocuMind.bat` to stop only the tracked DocuMind processes (verified by PID, executable path, start timestamp, and command line) while preserving unrelated processes, uploaded documents, and your SQLite database.

### 3. Manual Terminal Startup (Alternative)

```powershell
# Terminal 1 — Backend
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Terminal 2 — Frontend
cd frontend
npm run dev
```

Vite proxies `/api/*` requests to `http://localhost:8000` as configured in `frontend/vite.config.ts`.

---

## AI Provider Configuration

DocuMind **does not include a built-in LLM**; AI summarization and question answering require configuring a separate OpenAI-compatible provider in `.env` (never committed to Git):

```env
AI_PROVIDER=openai_compatible
AI_API_KEY=your-api-key-here
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
AI_TIMEOUT_SECONDS=30

DATABASE_PATH=backend/data/documind.db
UPLOAD_DIR=backend/uploads
# Fixed 10 MB maximum (10485760 bytes). Values <= 0 or > 10485760 are rejected at startup.
MAX_UPLOAD_BYTES=10485760
CORS_ORIGINS=http://localhost:5173
```

- **Without an API Key (`AI_API_KEY` empty)**: The backend starts normally (`GET /api/health` returns `{"status": "ok", "ai_configured": false}`). Upload, document storage, library filtering, deletion, and FTS5 keyword search all work without credentials. The sidebar status indicator links to **Settings** with setup steps, AI action buttons are disabled in the UI, and direct API calls to `/summary` or `/qa` return normalized HTTP `502 AI_NOT_CONFIGURED`.
- **Applying Changes**: After editing `.env`, restart DocuMind via `Stop-DocuMind.bat` followed by `Start-DocuMind.bat` and click **Recheck Status** in **Settings**.

---

## Testing & Verification Results

All automated checks were executed locally and pass cleanly:

| Check | Command | Result | Scope & Notes |
| --- | --- | --- | --- |
| Backend lint | `.\.venv\Scripts\python.exe -m ruff check backend` | **Passed** | Zero lint errors across `backend/` |
| Backend test suite | `.\.venv\Scripts\python.exe -m pytest backend/tests -v` | **38 passed** | Unit & FastAPI `TestClient` integration tests using SQLite/FTS5, `MockAIService`, and mocked `httpx` |
| Frontend TypeScript | `npx tsc --noEmit` *(in `frontend/`)* | **Passed** | Zero type errors |
| Frontend lint | `npm run lint` *(in `frontend/`)* | **Passed** | ESLint clean (`eslint .`) |
| Frontend test suite | `npm test` *(in `frontend/`)* | **18 passed** (5 files) | Vitest + React Testing Library tests with mocked `apiClient` |
| Production bundle | `npm run build` *(in `frontend/`)* | **Passed** | `tsc -b && vite build` (`dist/` generated) |

> **Verification Note**: Live external AI provider API calls were not tested in automated runs; AI integration tests validate prompt orchestration, citation verification, timeout handling, and key-redaction behavior offline using `MockAIService` and mocked `httpx` responses.

---

## Known Limitations

- **External AI Dependency**: Live summaries and Q&A require supplying an API key for a separately hosted OpenAI-compatible provider in `.env`.
- **Single-User Local App**: No authentication, user accounts, or role-based access control.
- **No Folders or Tags**: Library organization uses sorting and filtering by upload date, file format, status, and filename.
- **No OCR**: Image-only or scanned PDFs without selectable text are recorded with status `empty`.
- **Single-Document Q&A**: Questions are scoped to one selected `ready` document at a time; cross-document Q&A is outside MVP scope.
- **Scoped Search Limit**: Inside **Document Workspace -> Search Within Document**, the frontend queries `/api/search` (`limit=50` document matches) and filters client-side for the active document ID; if a very broad term matches more than 50 other documents first, matches in the active document could fall outside that window.
- **Summary Sampling**: Large documents sample representative chunks up to `12,000` characters for summarization to stay within request timeouts.
