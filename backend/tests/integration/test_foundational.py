"""Foundational verification tests for Phase 2 config, database, AI, and health API."""

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.ai.factory import get_ai_service
from backend.ai.mock_ai import MockAIService, UnconfiguredAIService
from backend.ai.openai_compatible import OpenAICompatibleAIService
from backend.core.config import FIXED_MAX_UPLOAD_BYTES, Settings
from backend.core.exceptions import AINotConfiguredError, AIProviderError, AITimeoutError
from backend.main import create_app


def test_settings_allows_empty_ai_key_and_rejects_oversized_limit(tmp_path) -> None:
    """Verify empty AI_API_KEY is allowed and MAX_UPLOAD_BYTES > 10 MB is rejected."""
    settings = Settings(
        ai_api_key="",
        database_path=tmp_path / "documind.db",
        upload_dir=tmp_path / "uploads",
        max_upload_bytes=FIXED_MAX_UPLOAD_BYTES,
    )
    assert settings.ai_configured is False

    with pytest.raises(ValueError, match="MAX_UPLOAD_BYTES"):
        Settings(
            database_path=tmp_path / "documind.db",
            upload_dir=tmp_path / "uploads",
            max_upload_bytes=FIXED_MAX_UPLOAD_BYTES + 1,
        )


def test_sqlite_schema_foreign_keys_and_fts5_initialized(db_connection) -> None:
    """Verify documents, chunks, summaries, and FTS5 tables exist with FK enforcement."""
    fk_row = db_connection.execute("PRAGMA foreign_keys;").fetchone()
    assert fk_row[0] == 1

    tables = {
        row[0]
        for row in db_connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table';"
        ).fetchall()
    }
    assert {"documents", "document_chunks", "chunks_fts", "document_summaries"} <= tables


@pytest.mark.anyio
async def test_ai_factory_unconfigured_guard_and_mock_service(tmp_path) -> None:
    """Verify unconfigured factory raises AINotConfiguredError and mock runs offline."""
    unconfigured_settings = Settings(
        ai_provider="openai_compatible",
        ai_api_key="",
        database_path=tmp_path / "documind.db",
        upload_dir=tmp_path / "uploads",
    )
    service = get_ai_service(unconfigured_settings)
    assert isinstance(service, UnconfiguredAIService)

    with pytest.raises(AINotConfiguredError) as exc_info:
        await service.summarize_document("notes.txt", [])
    assert exc_info.value.status_code == 502
    assert exc_info.value.error_code == "AI_NOT_CONFIGURED"

    mock_service = MockAIService()
    summary = await mock_service.summarize_document("notes.txt", [])
    assert "notes.txt" in summary.summary_text


@pytest.mark.anyio
async def test_openai_compatible_adapter_maps_timeout_and_errors_without_leaking_key(
    monkeypatch, tmp_path
) -> None:
    """Verify OpenAICompatibleAIService maps timeouts to 504 and errors to 502 safely."""
    secret = "super-secret-api-key"
    settings = Settings(
        ai_api_key=secret,
        ai_base_url="https://example.invalid/v1",
        ai_model="test-model",
        ai_timeout_seconds=1,
        database_path=tmp_path / "documind.db",
        upload_dir=tmp_path / "uploads",
    )
    adapter = OpenAICompatibleAIService(settings)

    async def raise_timeout(*args, **kwargs):
        raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx.AsyncClient, "post", raise_timeout)
    with pytest.raises(AITimeoutError) as timeout_exc:
        await adapter.summarize_document("doc.txt", [])
    assert timeout_exc.value.status_code == 504
    assert secret not in timeout_exc.value.detail

    async def return_bad_status(*args, **kwargs):
        return httpx.Response(status_code=500, json={"error": "upstream failure"})

    monkeypatch.setattr(httpx.AsyncClient, "post", return_bad_status)
    with pytest.raises(AIProviderError) as provider_exc:
        await adapter.answer_question("doc.txt", "What?", [])
    assert provider_exc.value.status_code == 502
    assert secret not in provider_exc.value.detail


def test_health_and_domain_error_handler(tmp_path) -> None:
    """Verify /api/health and uniform ErrorResponse JSON handling."""
    unconfigured = Settings(
        ai_api_key="",
        database_path=tmp_path / "db1.db",
        upload_dir=tmp_path / "u1",
    )
    app = create_app(unconfigured)

    @app.get("/api/_test-error")
    def trigger_domain_error():
        raise AINotConfiguredError("Missing AI key.")

    with TestClient(app) as client_off:
        resp_off = client_off.get("/api/health")
        assert resp_off.status_code == 200
        assert resp_off.json() == {"status": "ok", "ai_configured": False}

        err_resp = client_off.get("/api/_test-error")
        assert err_resp.status_code == 502
        assert err_resp.json() == {
            "detail": "Missing AI key.",
            "error_code": "AI_NOT_CONFIGURED",
        }
