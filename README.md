# DocuMind

**DocuMind** is an AI-powered intelligent document management system built as a clean, modular single-workspace MVP. Users can upload PDF, Word (`.docx`), plain-text (`.txt`), and Markdown (`.md`) documents, manage their library, search extracted contents by keyword, generate cached per-document AI summaries, and ask natural-language questions against a selected document with verifiable source citations.

---

## Key Features (MVP)

- **Validated Document Upload**: Drag-and-drop and file-picker upload supporting `.pdf`, `.docx`, `.txt`, and `.md` files up to **10 MB** (`10,485,760` bytes), with signature/encoding checks, filename sanitization, and UUID-keyed disk storage.
- **Document Library**: Browse uploaded files with metadata and readiness status (`ready`, `empty`, `error`), sort/filter by upload date, file type, or name, and delete documents with full SQLite + disk cleanup.
- **Full-Text Keyword Search**: Fast SQLite FTS5 (`unicode61`) keyword search across all `ready` documents with BM25 ranking and safe plain-text contextual snippets highlighted via character offsets.
- **AI Document Summaries**: On-demand per-document summaries persisted in SQLite (`document_summaries`) with optional refresh (`force_refresh`) and bounded representative chunk sampling (`<= 12,000` characters) for large documents.
- **Single-Document Grounded Q&A**: Natural-language question answering scoped strictly to one user-selected `ready` document, returning verified source citations (`document_name`, `page_number` / `section_label`, `chunk_index`, and excerpt) or an explicit insufficient-information response.

---

## Technology Stack

- **Backend**: Python 3.11+, FastAPI, Pydantic v2, Uvicorn, `httpx`
- **Document Parsing**: `pypdf` (PDF), `python-docx` (DOCX), UTF-8 stdlib decoding (TXT/MD)
- **Database & Retrieval**: SQLite (`PRAGMA foreign_keys = ON`) with FTS5 (`chunks_fts`) and local git-ignored file storage (`backend/uploads/`)
- **Frontend**: React 18, TypeScript, Vite, modular CSS (`>= 375px` mobile and `>= 1024px` desktop)
- **AI Integration**: Replaceable `AIService` abstraction (`OpenAICompatibleAIService` for runtime via `.env`, `MockAIService` for offline tests)
- **Testing & Quality**: `pytest`, FastAPI `TestClient`, `ruff`, `vitest`, `@testing-library/react`, `eslint`, `tsc`

---

## Project Architecture

```text
DocuMind/
├── .env.example                   # Environment template (no secrets)
├── pyproject.toml                 # Pytest & Ruff configuration
├── backend/
│   ├── main.py                    # FastAPI app factory, CORS, lifespan & error handlers
│   ├── core/                      # Env settings (config.py) & domain exceptions
│   ├── api/                       # FastAPI routers & dependency injection
│   ├── schemas/                   # Pydantic v2 request/response models
│   ├── services/                  # Validation, extraction, chunking, library, search & Q&A
│   ├── ai/                        # Replaceable AIService Protocol, prompts & adapters
│   ├── db/                        # SQLite schema.sql, connection bootstrap & repository
│   └── tests/                     # Offline unit & API integration tests
└── frontend/
    └── src/
        ├── App.tsx                # Unified single-workspace layout
        ├── components/            # UploadDropzone, DocumentLibrary, SearchPanel, SummaryPanel, QAPanel
        ├── services/              # Typed fetch API client
        ├── types/                 # TypeScript interfaces matching backend schemas
        └── __tests__/             # Vitest + React Testing Library tests
```

---

## Prerequisites

- **Python** `3.11+`
- **Node.js** `18+` (or `20+`) with `npm`
- **AI Provider Credentials** *(optional for startup, upload, library, and keyword search; required for live summary and Q&A endpoints)*

---

## Configuration

Copy `.env.example` to `.env` at the repository root (`.env` is excluded by `.gitignore`):

```env
AI_PROVIDER=openai_compatible
AI_API_KEY=your-api-key-here
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
AI_TIMEOUT_SECONDS=30

DATABASE_PATH=backend/data/documind.db
UPLOAD_DIR=backend/uploads
# Fixed 10 MB maximum (10485760 bytes). Startup rejects values <= 0 or > 10485760.
MAX_UPLOAD_BYTES=10485760
CORS_ORIGINS=http://localhost:5173
```

> **Optional AI Key at Startup**: If `AI_API_KEY` is empty, the backend starts normally (`GET /api/health` returns `{"status": "ok", "ai_configured": false}`). Upload, library management, and keyword search remain available, while summary and Q&A endpoints return HTTP `502 AI_NOT_CONFIGURED`.

---

## Local Setup & Startup

### 1. Backend (from repository root in Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Verify backend health at `http://localhost:8000/api/health`.

### 2. Frontend (in a second terminal)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser (Vite proxies `/api/*` requests to `http://localhost:8000`).

---

## Testing & Quality Checks

### Backend (Offline via `MockAIService`, `< 15s`)

```powershell
.\.venv\Scripts\python.exe -m ruff check backend
.\.venv\Scripts\python.exe -m pytest backend/tests -v
```

### Frontend

```powershell
cd frontend
npx tsc --noEmit
npm run lint
npm test
npm run build
```

---

## Known MVP Scope & Limitations

- **Single-User Local Workspace**: No authentication, user accounts, or multi-tenant permissions.
- **No Tags or Nested Folders**: Library organization uses sorting and filtering by upload date, file type, status, and filename.
- **No OCR**: Scanned image-only PDFs contain no selectable text and are recorded with status `empty`.
- **Single-Document Q&A**: Natural-language Q&A operates on one user-selected `ready` document at a time (no cross-document synthesis).
- **Keyword Retrieval & Summary Sampling**: Uses SQLite FTS5 keyword retrieval (no vector database) and samples up to `12,000` characters for very large summaries to respect the 30-second timeout budget.
