import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SummaryPanel } from "../components/SummaryPanel";
import * as apiClient from "../services/apiClient";
import type { DocumentDetailResponse, DocumentItem, SummaryResponse } from "../types/api";

const readyDocNoSummary: DocumentItem = {
  id: "doc-1",
  display_name: "report.pdf",
  file_type: "pdf",
  file_size_bytes: 2048,
  status: "ready",
  status_message: null,
  page_count: 4,
  char_count: 1800,
  uploaded_at: "2026-12-13T16:35:00Z",
  has_summary: false,
};

const readyDocWithSummary: DocumentItem = {
  ...readyDocNoSummary,
  id: "doc-2",
  display_name: "cached.pdf",
  has_summary: true,
};

const emptyDoc: DocumentItem = {
  ...readyDocNoSummary,
  id: "doc-3",
  display_name: "blank.pdf",
  status: "empty",
  status_message: "No readable text found.",
};

describe("SummaryPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("disables summary generation when no document or non-ready document is selected", () => {
    const { rerender } = render(<SummaryPanel selectedDocument={null} />);
    expect(screen.getByRole("button", { name: "Generate Summary" })).toBeDisabled();

    rerender(<SummaryPanel selectedDocument={emptyDoc} />);
    expect(screen.getByText(/is empty and cannot be summarized/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Generate Summary" })).toBeDisabled();
  });

  it("displays cached summary on document selection without re-requesting generation", async () => {
    const detailMock: DocumentDetailResponse = {
      ...readyDocWithSummary,
      summary: {
        summary_text: "Previously saved executive summary.",
        model_name: "mock-model",
        generated_at: "2026-12-13T16:40:00Z",
      },
    };
    const detailSpy = vi.spyOn(apiClient, "getDocumentDetail").mockResolvedValue(detailMock);
    const generateSpy = vi.spyOn(apiClient, "generateDocumentSummary");

    render(<SummaryPanel selectedDocument={readyDocWithSummary} />);

    expect(
      await screen.findByText("Previously saved executive summary."),
    ).toBeInTheDocument();
    expect(screen.getByText("Cached summary")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Refresh Summary" })).toBeInTheDocument();
    expect(detailSpy).toHaveBeenCalledWith("doc-2");
    expect(generateSpy).not.toHaveBeenCalled();
  });

  it("generates summary with loading state and retries cleanly on error", async () => {
    let resolveSummary!: (res: SummaryResponse) => void;
    const generateSpy = vi
      .spyOn(apiClient, "generateDocumentSummary")
      .mockRejectedValueOnce(new apiClient.ApiError("AI service not configured.", 502, "AI_NOT_CONFIGURED"))
      .mockImplementationOnce(
        () =>
          new Promise<SummaryResponse>((resolve) => {
            resolveSummary = resolve;
          }),
      );

    const onSummaryGenerated = vi.fn();
    render(
      <SummaryPanel
        selectedDocument={readyDocNoSummary}
        onSummaryGenerated={onSummaryGenerated}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: "Generate Summary" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("AI service not configured.");

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Generating document summary...")).toBeInTheDocument();

    resolveSummary({
      document_id: "doc-1",
      display_name: "report.pdf",
      summary_text: "Generated takeaways for report.pdf.",
      model_name: "mock-model",
      generated_at: "2026-12-13T16:45:00Z",
      cached: false,
    });

    await waitFor(() =>
      expect(screen.getByText("Generated takeaways for report.pdf.")).toBeInTheDocument(),
    );
    expect(generateSpy).toHaveBeenCalledWith("doc-1", false);
    expect(onSummaryGenerated).toHaveBeenCalledWith("doc-1");
  });
});
