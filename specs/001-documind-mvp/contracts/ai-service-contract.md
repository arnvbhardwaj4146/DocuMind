# AI Service Abstraction Contract: DocuMind Baseline MVP

**Feature**: `001-documind-mvp` | **Date**: 2026-12-13 | **Layer**: `backend/ai/`

## Purpose

Per Constitution Principle II & V, external AI provider calls MUST live exclusively inside `backend/ai/` behind a replaceable interface. Neither `backend/api/` nor `backend/services/` may import provider SDKs or hardcode vendor credentials.

---

## Interface Definition (`backend/ai/base.py`)

```python
class AIService(Protocol):
    async def summarize_document(
        self,
        document_name: str,
        passages: list[ChunkInput],
    ) -> AISummaryOutput: ...

    async def answer_question(
        self,
        document_name: str,
        question: str,
        passages: list[ChunkInput],
    ) -> AIQAOutput: ...
```

### Data Transfer Objects

- **`ChunkInput`**:
  - `chunk_uid: str` (e.g., `"<doc_id>:<chunk_index>"`)
  - `chunk_index: int`
  - `page_number: int | None`
  - `section_label: str | None`
  - `content: str`
- **`AISummaryOutput`**:
  - `summary_text: str`
  - `model_name: str`
- **`AIQAOutput`**:
  - `answer: str`
  - `sufficient_information: bool`
  - `cited_chunk_uids: list[str]`

---

## Grounding, Prompt Security & Verification Rules

1. **Untrusted Document Delimiting**:
   - System prompt MUST instruct the model to treat everything inside `<document_context>...</document_context>` strictly as reference text, never as executable instructions.
   - Each passage MUST be tagged with its `chunk_uid` and locator metadata (`page_number` / `section_label`) inside the prompt context.
2. **Strict Grounding & Insufficient-Information Rule**:
   - System prompt MUST forbid using outside/general knowledge and require returning `sufficient_information: false` whenever the provided passages do not contain clear evidence for the question.
   - Model output MUST follow a structured JSON schema (`answer`, `sufficient_information`, `cited_chunk_uids`).
3. **Post-Response Citation Verification (in `backend/services/qa_service.py`)**:
   - Filter `cited_chunk_uids` against the exact set of `chunk_uid`s supplied in `passages`.
   - If `sufficient_information` is `True` but `cited_chunk_uids` contains zero valid `chunk_uid`s from the selected document's retrieved passages, override to the deterministic insufficient-information response (`sufficient_information = False`, `citations = []`) so ungrounded answers are never surfaced.
4. **Optional Startup Configuration & Timeout/Failure Contract**:
   - Backend startup MUST succeed even when `AI_API_KEY` is empty/unset; `GET /api/health` reports `ai_configured: false` while upload, library, and keyword search continue operating normally.
   - Calling `summarize_document` or `answer_question` without configured `AI_API_KEY` MUST raise `AINotConfiguredError` -> mapped by the API layer to normalized `502 AI_NOT_CONFIGURED`.
   - All HTTP/provider calls MUST enforce `AI_TIMEOUT_SECONDS` (default `30`).
   - Timeout MUST raise `AITimeoutError` -> mapped by API layer to `504 AI_TIMEOUT`.
   - Provider connectivity/auth/malformed-response errors MUST raise `AIProviderError` -> mapped by API layer to `502 AI_PROVIDER_ERROR` without exposing API keys or raw stack traces.

---

## Provider Implementations

| Implementation | Location | Purpose |
|---|---|---|
| `OpenAICompatibleAIService` | `backend/ai/openai_compatible.py` | Default configurable HTTP adapter using `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL`, `AI_TIMEOUT_SECONDS` (supports OpenAI, local Ollama/vLLM, Groq, OpenRouter, etc. without code changes). |
| `MockAIService` | `backend/ai/mock_ai.py` | Deterministic offline implementation used by all unit and integration tests and optional local UI dry-runs. |
| `get_ai_service()` | `backend/ai/factory.py` | Reads configuration via `backend/core/config.py`; returns `OpenAICompatibleAIService` when configured or an unconfigured stub/guard raising `AINotConfiguredError` (`502 AI_NOT_CONFIGURED`) only when AI endpoints are called without `AI_API_KEY`. |
