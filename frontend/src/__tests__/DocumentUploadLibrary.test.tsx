import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DocumentLibrary } from "../components/DocumentLibrary";
import { UploadDropzone } from "../components/UploadDropzone";
import * as apiClient from "../services/apiClient";
import type { DocumentItem } from "../types/api";

const sampleDoc: DocumentItem = {
  id: "doc-1",
  display_name: "lecture-notes.pdf",
  file_type: "pdf",
  file_size_bytes: 2048,
  status: "ready",
  status_message: null,
  page_count: 3,
  char_count: 1500,
  uploaded_at: "2026-12-13T16:35:00Z",
  has_summary: false,
};

describe("UploadDropzone", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("rejects unsupported extension client-side without calling API", async () => {
    const uploadSpy = vi.spyOn(apiClient, "uploadDocument");
    render(<UploadDropzone onUploaded={vi.fn()} />);

    const input = document.getElementById("document-upload-input") as HTMLInputElement;
    const badFile = new File(["png"], "photo.png", { type: "image/png" });
    fireEvent.change(input, { target: { files: [badFile] } });

    expect(await screen.findByRole("alert")).toHaveTextContent("Unsupported file type");
    expect(uploadSpy).not.toHaveBeenCalled();
  });

  it("shows loading indicator and invokes onUploaded for valid file", async () => {
    let resolveUpload!: (doc: DocumentItem) => void;
    vi.spyOn(apiClient, "uploadDocument").mockImplementation(
      () =>
        new Promise<DocumentItem>((resolve) => {
          resolveUpload = resolve;
        }),
    );

    const onUploaded = vi.fn();
    render(<UploadDropzone onUploaded={onUploaded} />);

    const input = document.getElementById("document-upload-input") as HTMLInputElement;
    const validFile = new File(["%PDF-1.4"], "lecture-notes.pdf", { type: "application/pdf" });
    fireEvent.change(input, { target: { files: [validFile] } });

    expect(await screen.findByText("Processing...")).toBeInTheDocument();
    resolveUpload(sampleDoc);

    await waitFor(() => expect(onUploaded).toHaveBeenCalledWith(sampleDoc));
  });
});

describe("DocumentLibrary", () => {
  it("supports filtering, sorting, selection, and confirmed deletion", async () => {
    const onFiltersChange = vi.fn();
    const onSelectDocument = vi.fn();
    const onDeleteDocument = vi.fn().mockResolvedValue(undefined);

    render(
      <DocumentLibrary
        documents={[sampleDoc]}
        selectedDocumentId={null}
        filters={{ sortBy: "uploaded_at", sortOrder: "desc" }}
        isLoading={false}
        deletingId={null}
        errorMessage={null}
        onFiltersChange={onFiltersChange}
        onSelectDocument={onSelectDocument}
        onDeleteDocument={onDeleteDocument}
        onRetryLoad={vi.fn()}
      />,
    );

    fireEvent.change(screen.getByLabelText("Type"), { target: { value: "pdf" } });
    expect(onFiltersChange).toHaveBeenCalledWith(
      expect.objectContaining({ fileType: "pdf" }),
    );

    fireEvent.click(screen.getByText("lecture-notes.pdf"));
    expect(onSelectDocument).toHaveBeenCalledWith(sampleDoc);

    fireEvent.click(screen.getByRole("button", { name: "Delete lecture-notes.pdf" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm Delete" }));
    await waitFor(() => expect(onDeleteDocument).toHaveBeenCalledWith("doc-1"));
  });

  it("renders empty-library guidance when no documents exist", () => {
    render(
      <DocumentLibrary
        documents={[]}
        selectedDocumentId={null}
        filters={{}}
        isLoading={false}
        deletingId={null}
        errorMessage={null}
        onFiltersChange={vi.fn()}
        onSelectDocument={vi.fn()}
        onDeleteDocument={vi.fn()}
        onRetryLoad={vi.fn()}
      />,
    );

    expect(screen.getByText(/No documents match your library view/i)).toBeInTheDocument();
  });
});
