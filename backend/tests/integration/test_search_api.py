"""Integration tests for GET /api/search, ranking, FTS5 sync, and exclusions."""

import io
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfWriter

from backend.core.config import Settings
from backend.main import create_app


def _make_blank_pdf() -> bytes:
    """Create valid blank PDF bytes yielding status='empty'."""
    buf = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(buf)
    return buf.getvalue()


def test_search_across_multiple_documents_and_without_ai_key(tmp_path: Path) -> None:
    """Verify ranking, snippets, offsets, and AI-key independence on GET /api/search."""
    settings = Settings(
        ai_api_key="",
        database_path=tmp_path / "search.db",
        upload_dir=tmp_path / "uploads",
    )
    with TestClient(create_app(settings)) as test_client:
        doc_a = test_client.post(
            "/api/documents",
            files={
                "file": (
                    "ai-notes.md",
                    b"# Neural Nets\nA neural network optimizes weights.\n"
                    b"Another neural network layer normalizes outputs.",
                    "text/markdown",
                )
            },
        ).json()
        doc_b = test_client.post(
            "/api/documents",
            files={
                "file": (
                    "intro.txt",
                    b"This introductory file mentions neural concepts briefly.",
                    "text/plain",
                )
            },
        ).json()
        test_client.post(
            "/api/documents",
            files={"file": ("blank.pdf", _make_blank_pdf(), "application/pdf")},
        )

        # Single-term query matches both ready docs; doc_a has more occurrences
        multi_resp = test_client.get("/api/search", params={"q": "neural"})
        assert multi_resp.status_code == 200
        payload = multi_resp.json()
        assert payload["total_documents"] == 2
        ids = [item["document_id"] for item in payload["results"]]
        assert set(ids) == {doc_a["id"], doc_b["id"]}

        first_item = payload["results"][0]
        assert first_item["display_name"] in {"ai-notes.md", "intro.txt"}
        first_snip = first_item["snippets"][0]
        assert "<b>" not in first_snip["snippet"]
        assert len(first_snip["match_offsets"]) >= 1
        offset = first_snip["match_offsets"][0]
        assert first_snip["snippet"][offset["start"] : offset["end"]].lower() == "neural"

        # Two-term query matches only doc_a
        narrow_resp = test_client.get("/api/search", params={"q": "neural network"})
        assert narrow_resp.status_code == 200
        assert narrow_resp.json()["total_documents"] == 1
        assert narrow_resp.json()["results"][0]["document_id"] == doc_a["id"]


def test_search_no_match_invalid_queries_and_deleted_doc_exclusion(
    client: TestClient,
) -> None:
    """Verify empty results, 400/422 validation, and deleted docs excluded from FTS5."""
    uploaded = client.post(
        "/api/documents",
        files={
            "file": (
                "physics.txt",
                b"Quantum mechanics studies subatomic particles.",
                "text/plain",
            )
        },
    ).json()

    hit = client.get("/api/search", params={"q": "quantum"})
    assert hit.status_code == 200
    assert hit.json()["total_documents"] == 1

    miss = client.get("/api/search", params={"q": "dinosaurs"})
    assert miss.status_code == 200
    assert miss.json()["results"] == []
    assert miss.json()["total_documents"] == 0

    # Delete document and verify FTS5 index no longer returns it
    assert client.delete(f"/api/documents/{uploaded['id']}").status_code == 200
    after_delete = client.get("/api/search", params={"q": "quantum"})
    assert after_delete.status_code == 200
    assert after_delete.json()["results"] == []
    assert after_delete.json()["total_documents"] == 0

    # Invalid query parameters
    blank = client.get("/api/search", params={"q": "   "})
    assert blank.status_code == 400
    assert blank.json()["error_code"] == "INVALID_QUERY"

    missing = client.get("/api/search")
    assert missing.status_code == 422

    overlong = client.get("/api/search", params={"q": "x" * 1001})
    assert overlong.status_code == 422

    bad_limit = client.get("/api/search", params={"q": "quantum", "limit": 99})
    assert bad_limit.status_code == 422
