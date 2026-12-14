import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "../App";
import * as apiClient from "../services/apiClient";
import type { DocumentItem } from "../types/api";

const docOne: DocumentItem = {
  id: "doc-1",
  display_name: "architecture.pdf",
  file_type: "pdf",
  file_size_bytes: 4096,
  status: "ready",
  status_message: null,
  page_count: 6,
  char_count: 3200,
  uploaded_at: "2026-12-13T16:35:00Z",
  has_summary: false,
};

const docTwo: DocumentItem = {
  id: "doc-2",
  display_name: "notes.md",
  file_type: "md",
  file_size_bytes: 1024,
  status: "ready",
  status_message: null,
  page_count: null,
  char_count: 850,
  uploaded_at: "2026-12-13T16:40:00Z",
  has_summary: false,
};

describe("App unified workspace", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(apiClient, "getHealth").mockResolvedValue({ status: "ok", ai_configured: true });
  });

  it("integrates upload validation, library sort/filter, search, summary, Q&A, and delete", async () => {
    const listSpy = vi
      .spyOn(apiClient, "listDocuments")
      .mockResolvedValueOnce({ items: [], total: 0 })
      .mockResolvedValueOnce({ items: [docTwo, docOne], total: 2 })
      .mockResolvedValueOnce({ items: [docOne], total: 1 })
      .mockResolvedValueOnce({ items: [docTwo], total: 1 });

    vi.spyOn(apiClient, "uploadDocument").mockResolvedValue(docOne);
    vi.spyOn(apiClient, "searchDocuments").mockResolvedValue({
      query: "FastAPI",
      total_documents: 1,
      results: [
        {
          document_id: "doc-1",
          display_name: "architecture.pdf",
          file_type: "pdf",
          uploaded_at: "2026-12-13T16:35:00Z",
          match_count: 1,
          snippets: [
            {
              chunk_uid: "doc-1:0",
              chunk_index: 0,
              page_number: 2,
              section_label: null,
              snippet: "DocuMind uses FastAPI for the backend.",
              match_offsets: [{ start: 14, end: 21 }],
              matched_terms: ["FastAPI"],
            },
          ],
        },
      ],
    });
    vi.spyOn(apiClient, "generateDocumentSummary")
      .mockRejectedValueOnce(new apiClient.ApiError("Temporary AI timeout.", 504, "AI_TIMEOUT"))
      .mockResolvedValueOnce({
        document_id: "doc-1",
        display_name: "architecture.pdf",
        summary_text: "Architecture summary for doc-1.",
        model_name: "mock-model",
        generated_at: "2026-12-13T16:45:00Z",
        cached: false,
      });
    vi.spyOn(apiClient, "askDocumentQuestion").mockResolvedValue({
      document_id: "doc-1",
      document_name: "architecture.pdf",
      question: "What framework does backend use?",
      answer: "The backend uses FastAPI.",
      sufficient_information: true,
      citations: [
        {
          document_id: "doc-1",
          document_name: "architecture.pdf",
          chunk_uid: "doc-1:0",
          chunk_index: 0,
          page_number: 2,
          section_label: null,
          excerpt: "DocuMind uses FastAPI for the backend.",
        },
      ],
    });
    vi.spyOn(apiClient, "deleteDocument").mockResolvedValue({ deleted: true, id: "doc-1" });

    const { container } = render(<App />);

    // Initial unselected state prompts user in Q&A and disables summary button
    expect(
      await screen.findByText(/Select a ready document from the library to ask/i),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate Summary" })).toBeDisabled();

    // Unsupported upload triggers validation error client-side
    const input = document.getElementById("document-upload-input") as HTMLInputElement;
    fireEvent.change(input, {
      target: { files: [new File(["img"], "bad.png", { type: "image/png" })] },
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("Unsupported file type");

    // Valid upload populates library and selects doc-1
    fireEvent.change(input, {
      target: { files: [new File(["%PDF-1.4"], "architecture.pdf", { type: "application/pdf" })] },
    });
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Delete architecture.pdf" })).toBeInTheDocument(),
    );
    expect(screen.getAllByText("architecture.pdf").length).toBeGreaterThanOrEqual(3);

    // Filter library by type
    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "pdf" } });
    await waitFor(() =>
      expect(listSpy).toHaveBeenCalledWith(expect.objectContaining({ fileType: "pdf" })),
    );

    // Search and verify safe <mark> highlight
    fireEvent.change(screen.getByLabelText("Search documents"), { target: { value: "FastAPI" } });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() => expect(container.querySelectorAll("mark.search-highlight")).toHaveLength(1));

    // Summary failure -> Retry -> Success
    fireEvent.click(screen.getByRole("button", { name: "Generate Summary" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Temporary AI timeout.");
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Architecture summary for doc-1.")).toBeInTheDocument();

    // Ask grounded question on selected document
    fireEvent.change(screen.getByLabelText("Ask a question"), {
      target: { value: "What framework does backend use?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("The backend uses FastAPI.")).toBeInTheDocument();
    expect(screen.getByText("Source References (1)")).toBeInTheDocument();

    // Delete doc-1 and confirm selection & stale search hit are cleared
    fireEvent.click(screen.getByRole("button", { name: "Delete architecture.pdf" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm Delete" }));
    await waitFor(() => expect(screen.queryByText("architecture.pdf")).not.toBeInTheDocument());
    expect(
      screen.getByText(/Select a ready document from the library to ask/i),
    ).toBeInTheDocument();
  });

  it("shows non-intrusive status notice when AI credentials are not configured", async () => {
    vi.spyOn(apiClient, "getHealth").mockResolvedValue({ status: "ok", ai_configured: false });
    vi.spyOn(apiClient, "listDocuments").mockResolvedValue({ items: [], total: 0 });

    render(<App />);
    expect(
      await screen.findByText(/AI key not configured — upload, library, and keyword search/i),
    ).toBeInTheDocument();
  });
});
