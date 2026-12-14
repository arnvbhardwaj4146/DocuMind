import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { SearchPanel } from "../components/SearchPanel";
import * as apiClient from "../services/apiClient";
import type { SearchResponse } from "../types/api";

describe("SearchPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("prevents blank queries and prompts user for keywords", () => {
    const searchSpy = vi.spyOn(apiClient, "searchDocuments");
    render(
      <SearchPanel
        hasDocuments={true}
        selectedDocumentId={null}
        onSelectDocument={vi.fn()}
      />,
    );

    fireEvent.change(screen.getByLabelText("Search documents"), {
      target: { value: "   " },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    expect(screen.getByRole("status")).toHaveTextContent("Enter one or more keywords");
    expect(searchSpy).not.toHaveBeenCalled();
  });

  it("renders safe <mark> highlights using match_offsets without HTML injection", async () => {
    const mockResponse: SearchResponse = {
      query: "neural",
      total_documents: 1,
      results: [
        {
          document_id: "doc-1",
          display_name: "notes.md",
          file_type: "md",
          uploaded_at: "2026-12-13T16:35:00Z",
          match_count: 1,
          snippets: [
            {
              chunk_uid: "doc-1:0",
              chunk_index: 0,
              page_number: null,
              section_label: "Intro",
              snippet: "<script>alert(1)</script> neural network",
              match_offsets: [{ start: 26, end: 32 }],
              matched_terms: ["neural"],
            },
          ],
        },
      ],
    };

    let resolveSearch!: (data: SearchResponse) => void;
    vi.spyOn(apiClient, "searchDocuments").mockImplementation(
      () =>
        new Promise<SearchResponse>((resolve) => {
          resolveSearch = resolve;
        }),
    );

    const onSelectDocument = vi.fn();
    const { container } = render(
      <SearchPanel
        hasDocuments={true}
        selectedDocumentId={null}
        onSelectDocument={onSelectDocument}
      />,
    );

    fireEvent.change(screen.getByLabelText("Search documents"), {
      target: { value: "neural" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByText("Searching documents...")).toBeInTheDocument();
    resolveSearch(mockResponse);

    await waitFor(() => expect(screen.getByText("notes.md")).toBeInTheDocument());
    const marks = container.querySelectorAll("mark.search-highlight");
    expect(marks).toHaveLength(1);
    expect(marks[0].textContent).toBe("neural");
    // Script tag must remain plain escaped text, never an injected DOM <script>
    expect(container.querySelector("script")).toBeNull();
    expect(screen.getByText(/<script>alert\(1\)<\/script>/)).toBeInTheDocument();

    fireEvent.click(screen.getByText("notes.md"));
    expect(onSelectDocument).toHaveBeenCalledWith("doc-1");

    fireEvent.click(screen.getByRole("button", { name: "Clear" }));
    expect(screen.queryByText("notes.md")).not.toBeInTheDocument();
  });

  it("shows empty-results state and error retry banner", async () => {
    vi.spyOn(apiClient, "searchDocuments")
      .mockRejectedValueOnce(new apiClient.ApiError("Search service error.", 500, "ERR"))
      .mockResolvedValueOnce({ query: "missing", results: [], total_documents: 0 });

    render(
      <SearchPanel
        hasDocuments={true}
        selectedDocumentId={null}
        onSelectDocument={vi.fn()}
      />,
    );

    fireEvent.change(screen.getByLabelText("Search documents"), {
      target: { value: "missing" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Search service error.");
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));

    expect(
      await screen.findByText(/No matching documents found for "missing"/i),
    ).toBeInTheDocument();
  });
});
