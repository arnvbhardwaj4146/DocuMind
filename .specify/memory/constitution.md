<!--
Sync Impact Report
- Version change: uninitialized template -> 1.0.0
- Modified principles: Replaced 5 placeholder principles with 8 ratified DocuMind MVP principles (I through VIII)
- Added sections:
  - Core Principles (I. Code Quality & Modularity, II. Layered Architecture & Separation of Concerns, III. Fixed MVP Technology Stack, IV. Document & Credential Security, V. Grounded & Reliable AI Responses, VI. Pragmatic Testing & Error Handling, VII. Simple, Responsive & Intuitive User Experience, VIII. Spec-Driven Development)
  - MVP Scope & Operational Constraints
  - Development Workflow & Quality Gates
  - Governance
- Removed sections: None (all template placeholder sections populated)
- Follow-up TODOs: None
-->

# DocuMind Constitution

## Core Principles

### I. Code Quality & Modularity

**Version**: 1.0.0 | **Date**: 2026-12-13

Code MUST be readable, modular, maintainable, and reusable across the codebase:

- Functions MUST have a single clear responsibility and SHOULD NOT exceed 40 lines; source files SHOULD stay under 300 lines by splitting distinct concerns into focused modules.
- Python code MUST include type hints on all public functions, use Pydantic models for structured data, follow PEP 8 formatting (verified via `ruff` or `black`), and provide concise docstrings for modules, classes, and API endpoints.
- React frontend code MUST use functional components with hooks, isolate API calls from UI presentation components, and pass `eslint` checks with zero errors.
- Logic repeated 3 or more times MUST be extracted into a shared helper or service utility rather than copy-pasted.

**Rationale**: Clean, small, typed modules prevent technical debt during a rapid one-week MVP build and make debugging straightforward for a beginner-to-intermediate developer.

### II. Layered Architecture & Separation of Concerns

**Version**: 1.0.0 | **Date**: 2026-12-13

The system MUST enforce strict separation between frontend presentation, HTTP routing, business logic, persistence, and AI services:

- The codebase MUST be organized into distinct layers:
  - `frontend/`: React + Vite UI components, client state, and HTTP client helpers (MUST NOT contain business rules or AI prompts).
  - `backend/api/`: FastAPI route handlers and request/response schemas (MUST NOT contain raw SQL queries or direct AI SDK calls).
  - `backend/services/`: Core business logic for document ingestion, text extraction, chunking, retrieval, and Q&A orchestration.
  - `backend/ai/`: Thin adapter wrapping the LLM/embedding client, prompt templates, and citation formatting.
  - `backend/db/`: SQLite initialization, schema definitions, and data-access functions.
- Route handlers MUST delegate all domain operations to `backend/services/` and return structured Pydantic responses.
- AI provider SDK calls MUST exist solely inside `backend/ai/` behind a simple interface so models or providers can be swapped without modifying routes or UI code.

**Rationale**: Clear layer boundaries keep the codebase easy to understand, mock, and test independently without introducing microservice complexity unsuitable for a one-week MVP.

### III. Fixed MVP Technology Stack

**Version**: 1.0.0 | **Date**: 2026-12-13

All MVP components MUST adhere to the approved, beginner-friendly technology stack:

- Backend: Python (3.11+) with FastAPI and Pydantic v2.
- Frontend: React with Vite.
- Initial Database: SQLite for document metadata, chunks/index records, and query history, paired with local filesystem storage for uploaded files in a git-ignored directory.
- Additional infrastructure services (such as external SQL servers, Redis, message brokers, or container orchestration) MUST NOT be added during the one-week MVP unless ratified through a constitution amendment.

**Rationale**: Standardizing on a lightweight, single-node stack minimizes setup friction, avoids infrastructure debugging, and enables reliable local development within a seven-day schedule.

### IV. Document & Credential Security

**Version**: 1.0.0 | **Date**: 2026-12-13

User documents and external credentials MUST be protected by verifiable security controls from day one:

- API keys and secrets MUST be loaded strictly from environment variables (e.g., `.env` excluded via `.gitignore`) and MUST NEVER be hardcoded in source files, committed to Git, logged, or exposed to the frontend bundle.
- Document upload endpoints MUST enforce an explicit allowlist of supported file types (`.pdf`, `.txt`, `.md`, `.docx` for MVP), validate MIME types/file headers, and enforce a maximum file size of 10 MB (returning HTTP `413` for oversized files and `400`/`415` for unsupported types).
- Uploaded filenames MUST be sanitized to strip path traversal characters (`../`, `\`, null bytes) and stored on disk using generated UUID filenames; original filenames MUST only be stored as escaped metadata in SQLite.
- Extracted document text MUST be treated as untrusted input: AI prompts MUST separate system instructions from retrieved document content, and the frontend MUST render text safely without raw HTML injection (`dangerouslySetInnerHTML` is prohibited).

**Rationale**: Document management systems handle sensitive user uploads and paid AI credentials; simple, non-negotiable upload guards and secret hygiene block the highest-risk vulnerabilities with minimal effort.

### V. Grounded & Reliable AI Responses

**Version**: 1.0.0 | **Date**: 2026-12-13

All AI-generated answers MUST prioritize factual grounding, traceability, and honest uncertainty handling:

- Answers to document queries MUST be grounded exclusively in retrieved text chunks from the user's uploaded documents; the model MUST be instructed not to invent facts outside the provided context.
- Every non-empty answer MUST include structured source references identifying the source document name and location metadata (page number, section title, or chunk index where available) for supporting claims.
- When retrieved context is empty, below the configured similarity/relevance threshold, or insufficient to answer the question, the system MUST explicitly inform the user that the uploaded documents do not contain enough information to answer reliably.
- External AI calls MUST enforce a request timeout (maximum 30 seconds) and return a clear, non-crashing error response if the provider fails or times out.

**Rationale**: Users depend on DocuMind for accurate answers about their own documents; verifiable citations and explicit "insufficient information" responses prevent silent hallucinations.

### VI. Pragmatic Testing & Error Handling

**Version**: 1.0.0 | **Date**: 2026-12-13

Testing and error handling MUST provide reliable safety nets tailored to a one-week MVP scope:

- Backend unit tests (`pytest`) MUST cover 100% of core validation and utility logic—specifically file validation, filename sanitization, text chunking, citation formatting, and insufficient-context fallback behavior—using mocked AI responses so the suite runs offline in under 15 seconds.
- Backend integration tests (`pytest` with FastAPI `TestClient`) MUST exercise every MVP API endpoint (upload, list, delete, and query) against an isolated temporary SQLite database, testing both success paths and invalid-input failure paths.
- All API endpoints MUST validate inputs and return consistent JSON error payloads containing a clear `detail` message and accurate `4xx`/`5xx` HTTP status codes, without exposing internal stack traces to clients.
- Critical frontend workflows (uploading a file, viewing uploaded documents, submitting a query, and inspecting citations or error messages) MUST pass either automated component tests or a documented end-to-end verification checklist before feature completion.

**Rationale**: Focusing automated tests on validation, API contracts, and mocked AI boundaries catches breaking bugs quickly without imposing unrealistic full-UI test coverage on a one-week MVP.

### VII. Simple, Responsive & Intuitive User Experience

**Version**: 1.0.0 | **Date**: 2026-12-13

The user interface MUST remain uncluttered, responsive, and easy to use without documentation:

- The core MVP workflow—uploading a document, confirming its readiness, asking a question, and reviewing the cited answer—MUST be completable within a clean single-page or 2-to-3-view layout with zero hidden configuration steps.
- All asynchronous operations (upload, text extraction, AI querying) MUST display visible loading feedback within 200 ms and present actionable, human-readable error states with a retry option on failure.
- The layout MUST be responsive across desktop (`>= 1024px`) and mobile (`>= 375px`) viewports without horizontal scrolling or overlapping controls.
- Core interactive controls MUST support keyboard submission (`Enter` to ask a question, `Tab` navigation), accessible labels, and clear empty-state prompts when no documents exist.

**Rationale**: Simplicity and immediate visual feedback deliver a polished user experience while keeping UI state management manageable for a beginner-to-intermediate developer.

### VIII. Spec-Driven Development

**Version**: 1.0.0 | **Date**: 2026-12-13

All product features MUST follow Spec-Driven Development before and during implementation:

- Implementation code MUST NOT be written for a feature until its specification (`spec.md`) with clear user stories and measurable acceptance criteria, technical plan (`plan.md`), and ordered task breakdown (`tasks.md`) are established.
- Every pull request, commit, or implementation task MUST map directly to an approved requirement in `spec.md`; new ideas discovered mid-sprint MUST be logged as spec updates or deferred to post-MVP rather than implemented ad hoc.
- A feature MUST NOT be marked complete until all acceptance criteria in its `spec.md` and all applicable principles in this constitution are verified.

**Rationale**: Establishing requirements and acceptance criteria upfront eliminates rework, controls scope creep, and keeps a one-week MVP deliverable on schedule.

## MVP Scope & Operational Constraints

- **Timeline Constraint**: All architectural, testing, and UX decisions MUST remain achievable within a 7-day MVP build by a beginner-to-intermediate developer. Complexity without immediate user value (e.g., multi-tenant RBAC, distributed queues, or custom vector database clusters) is explicitly out of scope for v1.0.0 unless amended.
- **Configuration Hygiene**: A `.env.example` file documenting required environment variables (without real secret values) MUST be kept up to date whenever new configuration keys are added.
- **Local Reproducibility**: The backend and frontend MUST each start cleanly on a developer machine using documented setup commands and local SQLite storage with zero external cloud dependencies other than the configured AI provider API.

## Development Workflow & Quality Gates

- **Spec Kit Sequence**: Features follow the sequence `/speckit-specify` -> `/speckit-plan` -> `/speckit-tasks` -> `/speckit-implement`, validated with `/speckit-analyze` or checklists as needed.
- **Pre-Implementation Gate**: Before writing code for a task, verify that `spec.md` acceptance criteria are unambiguous and the planned modules match Principle II's layer boundaries.
- **Pre-Completion Gate**: Before completing any feature task, run backend `pytest` unit/integration tests, run configured linters, verify no secrets or uploaded binaries are tracked by Git, and confirm all `spec.md` acceptance criteria pass.

## Governance

- This constitution supersedes ad-hoc coding preferences and informal conventions across all DocuMind MVP work.
- **Amendment Procedure**: Any change to these principles requires updating `.specify/memory/constitution.md`, bumping the semantic version, updating `Last Amended` to the current ISO date (`YYYY-MM-DD`), and documenting the rationale for the change.
- **Versioning Policy**:
  - `MAJOR`: Removing, relaxing, or making backward-incompatible changes to existing non-negotiable principles.
  - `MINOR`: Adding a new principle or materially expanding measurable standards within existing principles.
  - `PATCH`: Wording clarifications, typo fixes, or non-semantic refinements.
- **Compliance Review**: Every specification (`spec.md`), plan (`plan.md`), and task execution (`tasks.md`) MUST include a constitution compliance check verifying alignment with Principles I through VIII; any intentional exception MUST be explicitly documented and justified in `plan.md`.

**Version**: 1.0.0 | **Ratified**: 2026-12-13 | **Last Amended**: 2026-12-13
