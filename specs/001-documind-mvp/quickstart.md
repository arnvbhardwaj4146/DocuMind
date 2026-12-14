# Quickstart & Validation Guide: DocuMind Baseline MVP

**Feature**: `001-documind-mvp` | **Date**: 2026-12-13 | **Plan**: [plan.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/plan.md)

## Prerequisites

- **Python**: `3.11+`
- **Node.js**: `18+` (or `20+`) with `npm`
- **AI Provider Credentials** *(optional for startup/upload/search; required for live summary/Q&A)*: An OpenAI-compatible API key, base URL, and model identifier; automated tests run offline with `MockAIService`.

---

## 1. Environment Configuration

Copy `.env.example` to `.env` at the repository root (or inside `backend/` per setup convention; `.env` MUST stay git-ignored):

```env
AI_PROVIDER=openai_compatible
AI_API_KEY=your-api-key-here
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
AI_TIMEOUT_SECONDS=30

DATABASE_PATH=backend/data/documind.db
UPLOAD_DIR=backend/uploads
# Fixed 10 MB maximum (startup rejects values <= 0 or > 10485760)
MAX_UPLOAD_BYTES=10485760
CORS_ORIGINS=http://localhost:5173
```

---

## 2. Local Backend Setup & Run

From the repository root (Windows PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Expected verification:
- `GET http://localhost:8000/api/health` returns `{"status": "ok", "ai_configured": true}` (or `"ai_configured": false` when `AI_API_KEY` is empty, in which case upload, library, and keyword search still work while summary/Q&A return `502 AI_NOT_CONFIGURED`).
- SQLite database initializes automatically at `backend/data/documind.db` with foreign keys and FTS5 tables enabled (see [data-model.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/data-model.md)).

---

## 3. Local Frontend Setup & Run

In a second terminal from `frontend/`:

```powershell
cd frontend
npm install
npm run dev
```

Expected verification:
- Vite serves the UI at `http://localhost:5173` and connects to the FastAPI backend (`http://localhost:8000/api` via Vite proxy or `VITE_API_BASE_URL`).

---

## 4. Automated Test & Lint Commands

### Backend (Offline, < 15 seconds)

```powershell
pytest backend/tests -v
ruff check backend
```

### Frontend

```powershell
cd frontend
npm run lint
npm test
```

---

## 5. End-to-End Acceptance Validation Scenarios

Validate against [spec.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/spec.md) (`SC-001`–`SC-007`) and [api-contracts.md](file:///c:/Users/arnvb/OneDrive/Desktop/DocuMind/specs/001-documind-mvp/contracts/api-contracts.md):

1. **Upload & Validation (`SC-001`, `SC-006`)**:
   - Upload valid `.pdf`, `.docx`, `.txt`, and `.md` files (`<= 10 MB`) -> each shows loading feedback within `200 ms`, transitions to `ready`, and persists across page reload.
   - Attempt `.exe` / `.png` upload -> rejected with `415` and clear allowed-formats message.
   - Attempt `> 10 MB` file -> rejected with `413` and clear size-limit message.
   - Attempt empty `.txt` or blank PDF -> recorded as `empty` with clear explanation, no crash.
2. **Library Sort, Filter & Delete (`US1-AS3`, `US1-AS4`)**:
   - Sort by `uploaded_at`, `name`, and `file_type`; filter by file type; confirm order updates without modifying stored data.
   - Delete one document -> removed from library list, search hits, and disk storage.
3. **Keyword Search (`SC-003`)**:
   - Search for a known term across multiple ready documents -> matching files and contextual snippets appear in `< 2 seconds`.
   - Search for a nonsense term -> friendly empty-results message shown.
4. **Summary Generation (`US4`, `SC-005`)**:
   - Select a ready document and trigger "Generate Summary" -> loading indicator appears within `200 ms`, summary renders within `30 seconds`, and remains cached on revisit.
5. **Single-Document Q&A & Grounding (`FR-010`–`FR-012`, `SC-004`)**:
   - Open Q&A without selecting a document -> system prompts user to select a ready document.
   - Select Document A and ask a question answered inside Document A -> grounded answer displays with source citation (`document_name` + `page_number`/`section_label`/`chunk_index`).
   - With Document A still selected, ask a question whose answer only exists in Document B (or nowhere) -> system responds that the selected document lacks sufficient information and displays zero fabricated citations.
6. **Responsive Viewports (`SC-007`)**:
   - Verify desktop (`>= 1024px`) and mobile (`375px`) layouts render all controls cleanly with zero horizontal scrolling.
