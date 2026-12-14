"""Integration tests for POST /api/documents/{document_id}/qa."""

import io
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from backend.ai.base import ChunkInput
from backend.api.dependencies import get_ai_service_dep
from backend.core.config import Settings
from backend.core.exceptions import AIProviderError, AITimeoutError
from backend.main import create_app


def _make_blank_pdf_bytes() -> bytes:
    """Create valid blank PDF bytes producing status='empty'."""
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(buf)
    return buf.getvalue()


def test_qa_grounded_citations_and_strict_single_doc_isolation(client: TestClient) -> None:
    """Verify Q&A cites selected Doc A and ignores facts present only in Doc B."""
    doc_a = client.post(
        "/api/documents",
        files={
            "file": (
                "backend-guide.md",
                b"# Backend\nDocuMind backend uses FastAPI and SQLite for storage.",
                "text/markdown",
            )
        },
    ).json()
    client.post(
        "/api/documents",
        files={
            "file": (
                "frontend-guide.md",
                b"# Frontend\nThe React client builds with Vite and TypeScript.",
                "text/markdown",
            )
        },
    )

    grounded = client.post(
        f"/api/documents/{doc_a['id']}/qa",
        json={"question": "What does DocuMind backend use for storage?"},
    )
    assert grounded.status_code == 200
    data = grounded.json()
    assert data["document_id"] == doc_a["id"]
    assert data["document_name"] == "backend-guide.md"
    assert data["sufficient_information"] is True
    assert len(data["citations"]) == 1
    assert data["citations"][0]["document_id"] == doc_a["id"]
    assert data["citations"][0]["section_label"] == "Backend"

    # Ask Doc A a question whose answer only exists in Doc B
    isolated = client.post(
        f"/api/documents/{doc_a['id']}/qa",
        json={"question": "Does the React client compile with Vite?"},
    )
    assert isolated.status_code == 200
    iso_data = isolated.json()
    assert iso_data["sufficient_information"] is False
    assert iso_data["citations"] == []


def test_qa_missing_not_ready_and_invalid_question_errors(client: TestClient) -> None:
    """Verify 404, 400 DOCUMENT_NOT_READY, 400 INVALID_QUERY, and 422 validation."""
    empty_doc = client.post(
        "/api/documents",
        files={"file": ("blank.pdf", _make_blank_pdf_bytes(), "application/pdf")},
    ).json()

    not_found = client.post("/api/documents/unknown-id/qa", json={"question": "Any?"})
    assert not_found.status_code == 404
    assert not_found.json()["error_code"] == "DOCUMENT_NOT_FOUND"

    not_ready = client.post(f"/api/documents/{empty_doc['id']}/qa", json={"question": "Any?"})
    assert not_ready.status_code == 400
    assert not_ready.json()["error_code"] == "DOCUMENT_NOT_READY"

    ready_doc = client.post(
        "/api/documents",
        files={"file": ("notes.txt", b"Sample text.", "text/plain")},
    ).json()

    blank_q = client.post(f"/api/documents/{ready_doc['id']}/qa", json={"question": "   "})
    assert blank_q.status_code == 400
    assert blank_q.json()["error_code"] == "INVALID_QUERY"

    overlong_q = client.post(
        f"/api/documents/{ready_doc['id']}/qa", json={"question": "x" * 1001}
    )
    assert overlong_q.status_code == 422


def test_qa_missing_ai_key_and_provider_failures_return_normalized_errors(
    tmp_path: Path,
) -> None:
    """Verify 502 AI_NOT_CONFIGURED, 504 AI_TIMEOUT, and 502 AI_PROVIDER_ERROR."""
    settings = Settings(
        ai_provider="openai_compatible",
        ai_api_key="",
        database_path=tmp_path / "qa.db",
        upload_dir=tmp_path / "uploads",
    )
    app = create_app(settings)

    with TestClient(app) as test_client:
        doc = test_client.post(
            "/api/documents",
            files={"file": ("doc.txt", b"Python and FastAPI notes.", "text/plain")},
        ).json()

        unconfigured = test_client.post(
            f"/api/documents/{doc['id']}/qa",
            json={"question": "What does Python use?"},
        )
        assert unconfigured.status_code == 502
        assert unconfigured.json()["error_code"] == "AI_NOT_CONFIGURED"

        class _TimeoutAI:
            async def summarize_document(self, document_name: str, passages: list[ChunkInput]):
                raise AITimeoutError("Request timed out.")

            async def answer_question(
                self, document_name: str, question: str, passages: list[ChunkInput]
            ):
                raise AITimeoutError("AI request timed out after 30 seconds.")

        app.dependency_overrides[get_ai_service_dep] = lambda: _TimeoutAI()
        timed_out = test_client.post(
            f"/api/documents/{doc['id']}/qa",
            json={"question": "What does Python use?"},
        )
        assert timed_out.status_code == 504
        assert timed_out.json()["error_code"] == "AI_TIMEOUT"
        assert "Traceback" not in timed_out.text

        class _FailingAI:
            async def summarize_document(self, document_name: str, passages: list[ChunkInput]):
                raise AIProviderError("Provider error.")

            async def answer_question(
                self, document_name: str, question: str, passages: list[ChunkInput]
            ):
                raise AIProviderError("AI provider rejected the request.")

        app.dependency_overrides[get_ai_service_dep] = lambda: _FailingAI()
        failed = test_client.post(
            f"/api/documents/{doc['id']}/qa",
            json={"question": "What does Python use?"},
        )
        assert failed.status_code == 502
        assert failed.json()["error_code"] == "AI_PROVIDER_ERROR"
        assert "Traceback" not in failed.text


def test_summary_generation_caching_refresh_and_detail_persistence(
    client: TestClient,
) -> None:
    """Verify summary generation, caching, force_refresh, and detail persistence."""
    doc = client.post(
        "/api/documents",
        files={
            "file": (
                "overview.md",
                b"# Overview\nDocuMind organizes documents and cites grounded answers.",
                "text/markdown",
            )
        },
    ).json()

    # Empty body defaults force_refresh=False
    first = client.post(f"/api/documents/{doc['id']}/summary")
    assert first.status_code == 200
    first_data = first.json()
    assert first_data["cached"] is False
    assert first_data["document_id"] == doc["id"]
    assert "overview.md" in first_data["summary_text"]

    # Second call serves cached summary
    second = client.post(f"/api/documents/{doc['id']}/summary", json={"force_refresh": False})
    assert second.status_code == 200
    assert second.json()["cached"] is True
    assert second.json()["summary_text"] == first_data["summary_text"]

    # Document detail and list expose cached summary metadata
    detail = client.get(f"/api/documents/{doc['id']}").json()
    assert detail["summary"]["summary_text"] == first_data["summary_text"]
    listed = client.get("/api/documents").json()
    assert listed["items"][0]["has_summary"] is True

    # Force refresh regenerates with cached=False
    refreshed = client.post(f"/api/documents/{doc['id']}/summary", json={"force_refresh": True})
    assert refreshed.status_code == 200
    assert refreshed.json()["cached"] is False


def test_summary_errors_not_ready_missing_unconfigured_timeout_and_provider_error(
    client: TestClient,
    tmp_path: Path,
) -> None:
    """Verify summary 404, 400 DOCUMENT_NOT_READY, 502 AI_NOT_CONFIGURED, 504, and 502."""
    empty_doc = client.post(
        "/api/documents",
        files={"file": ("blank.pdf", _make_blank_pdf_bytes(), "application/pdf")},
    ).json()

    assert client.post("/api/documents/missing-doc/summary").status_code == 404
    not_ready = client.post(f"/api/documents/{empty_doc['id']}/summary")
    assert not_ready.status_code == 400
    assert not_ready.json()["error_code"] == "DOCUMENT_NOT_READY"

    settings = Settings(
        ai_provider="openai_compatible",
        ai_api_key="",
        database_path=tmp_path / "summary.db",
        upload_dir=tmp_path / "summary_uploads",
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        doc = test_client.post(
            "/api/documents",
            files={"file": ("doc.txt", b"Summary test content.", "text/plain")},
        ).json()

        unconfigured = test_client.post(f"/api/documents/{doc['id']}/summary")
        assert unconfigured.status_code == 502
        assert unconfigured.json()["error_code"] == "AI_NOT_CONFIGURED"

        class _TimeoutAI:
            async def summarize_document(self, document_name: str, passages: list[ChunkInput]):
                raise AITimeoutError("AI request timed out after 30 seconds.")

            async def answer_question(
                self, document_name: str, question: str, passages: list[ChunkInput]
            ):
                raise AITimeoutError("AI request timed out.")

        app.dependency_overrides[get_ai_service_dep] = lambda: _TimeoutAI()
        timed_out = test_client.post(f"/api/documents/{doc['id']}/summary")
        assert timed_out.status_code == 504
        assert timed_out.json()["error_code"] == "AI_TIMEOUT"
        assert "Traceback" not in timed_out.text

        class _FailingAI:
            async def summarize_document(self, document_name: str, passages: list[ChunkInput]):
                raise AIProviderError("Upstream provider error.")

            async def answer_question(
                self, document_name: str, question: str, passages: list[ChunkInput]
            ):
                raise AIProviderError("Upstream provider error.")

        app.dependency_overrides[get_ai_service_dep] = lambda: _FailingAI()
        failed = test_client.post(f"/api/documents/{doc['id']}/summary")
        assert failed.status_code == 502
        assert failed.json()["error_code"] == "AI_PROVIDER_ERROR"
        assert "Traceback" not in failed.text
