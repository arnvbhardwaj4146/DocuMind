import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { QAPanel } from "../components/QAPanel";
import * as apiClient from "../services/apiClient";
import type { DocumentItem, QAResponse } from "../types/api";

const readyDoc: DocumentItem = {
  id: "doc-1",
  display_name: "lecture-notes.pdf",
  file_type: "pdf",
  file_size_bytes: 2048,
  status: "ready",
  status_message: null,
  page_count: 5,
  char_count: 2500,
  uploaded_at: "2026-12-13T16:35:00Z",
  has_summary: false,
};

const emptyDoc: DocumentItem = {
  ...readyDoc,
  id: "doc-2",
  display_name: "blank.pdf",
  status: "empty",
  status_message: "No readable text found.",
};

describe("QAPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("prompts for document selection and disables submission when none is selected", () => {
    render(<QAPanel selectedDocument={null} />);

    expect(
      screen.getByText(/Select a ready document from the library to ask/i),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Ask a question")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Ask" })).toBeDisabled();
  });

  it("blocks Q&A when selected document is not ready", () => {
    render(<QAPanel selectedDocument={emptyDoc} />);

    expect(screen.getByText(/is empty and cannot be queried/i)).toBeInTheDocument();
    expect(screen.getByLabelText("Ask a question")).toBeDisabled();
  });

  it("shows loading state, grounded answer, and structured source citations", async () => {
    const mockQa: QAResponse = {
      document_id: "doc-1",
      document_name: "lecture-notes.pdf",
      question: "What are the limitations?",
      answer: "The paper cites small sample size.",
      sufficient_information: true,
      citations: [
        {
          document_id: "doc-1",
          document_name: "lecture-notes.pdf",
          chunk_uid: "doc-1:2",
          chunk_index: 2,
          page_number: 4,
          section_label: "Conclusion",
          excerpt: "Sample size was limited to 24 participants.",
        },
      ],
    };

    let resolveQa!: (res: QAResponse) => void;
    vi.spyOn(apiClient, "askDocumentQuestion").mockImplementation(
      () =>
        new Promise<QAResponse>((resolve) => {
          resolveQa = resolve;
        }),
    );

    render(<QAPanel selectedDocument={readyDoc} />);
    fireEvent.change(screen.getByLabelText("Ask a question"), {
      target: { value: "What are the limitations?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByText("Generating grounded answer...")).toBeInTheDocument();
    resolveQa(mockQa);

    await waitFor(() =>
      expect(screen.getByText("The paper cites small sample size.")).toBeInTheDocument(),
    );
    expect(screen.getByText("Source References (1)")).toBeInTheDocument();
    expect(
      screen.getByText("lecture-notes.pdf • Page 4 • Conclusion • Passage 3"),
    ).toBeInTheDocument();
    expect(screen.getByText("Sample size was limited to 24 participants.")).toBeInTheDocument();
  });

  it("displays insufficient-information notice and preserves question on error retry", async () => {
    vi.spyOn(apiClient, "askDocumentQuestion")
      .mockRejectedValueOnce(new apiClient.ApiError("AI provider error.", 502, "AI_PROVIDER_ERROR"))
      .mockResolvedValueOnce({
        document_id: "doc-1",
        document_name: "lecture-notes.pdf",
        question: "What was the 2024 budget?",
        answer: "The selected document does not contain sufficient information.",
        sufficient_information: false,
        citations: [],
      });

    render(<QAPanel selectedDocument={readyDoc} />);
    const input = screen.getByLabelText("Ask a question") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "What was the 2024 budget?" } });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("AI provider error.");
    expect(input.value).toBe("What was the 2024 budget?");

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(
      await screen.findByText("The selected document does not contain sufficient information."),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Source References/i)).not.toBeInTheDocument();
  });
});
