import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import type { DocumentItem } from "../types/api";

const mockApi = vi.hoisted(() => ({
  getHealth: vi.fn(),
  listDocuments: vi.fn(),
  uploadDocument: vi.fn(),
  deleteDocument: vi.fn(),
  searchDocuments: vi.fn(),
  getDocumentDetail: vi.fn(),
  generateDocumentSummary: vi.fn(),
  askDocumentQuestion: vi.fn(),
}));

vi.mock("../services/apiClient", () => ({
  ApiError: class ApiError extends Error {
    code: string;
    status: number;
    constructor(message: string, code = "ERROR", status = 400) {
      super(message);
      this.code = code;
      this.status = status;
    }
  },
  getHealth: mockApi.getHealth,
  listDocuments: mockApi.listDocuments,
  uploadDocument: mockApi.uploadDocument,
  deleteDocument: mockApi.deleteDocument,
  searchDocuments: mockApi.searchDocuments,
  getDocumentDetail: mockApi.getDocumentDetail,
  generateDocumentSummary: mockApi.generateDocumentSummary,
  askDocumentQuestion: mockApi.askDocumentQuestion,
}));

const baseDoc: DocumentItem = {
  id: "doc-1",
  display_name: "project-brief.pdf",
  file_type: "pdf",
  file_size_bytes: 20480,
  status: "ready",
  status_message: null,
  uploaded_at: "2026-12-01T10:00:00Z",
  page_count: 5,
  char_count: 4200,
  has_summary: false,
};

const uploadedDoc: DocumentItem = {
  id: "doc-2",
  display_name: "research-notes.txt",
  file_type: "txt",
  file_size_bytes: 1024,
  status: "ready",
  status_message: null,
  uploaded_at: "2026-12-02T12:00:00Z",
  page_count: null,
  char_count: 900,
  has_summary: false,
};

describe("App redesigned SaaS workspace", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockApi.getHealth.mockResolvedValue({
      status: "ok",
      database: "ok",
      storage: "ok",
      ai_configured: true,
    });
    mockApi.listDocuments.mockResolvedValue({
      items: [baseDoc],
      total: 1,
    });
    mockApi.getDocumentDetail.mockResolvedValue({
      ...baseDoc,
      summary: null,
    });
  });

  it("renders the Home dashboard, handles upload, and opens the Document Workspace tabs", async () => {
    mockApi.uploadDocument.mockResolvedValue(uploadedDoc);
    mockApi.generateDocumentSummary.mockResolvedValue({
      document_id: uploadedDoc.id,
      summary_text: "Concise executive summary of research notes.",
      generated_at: "2026-12-02T12:05:00Z",
      model_name: "gpt-4o-mini",
      cached: false,
    });
    mockApi.askDocumentQuestion.mockResolvedValue({
      document_id: uploadedDoc.id,
      document_name: uploadedDoc.display_name,
      question: "What is the main focus?",
      answer: "The notes focus on retrieval evaluation.",
      sufficient_information: true,
      citations: [
        {
          chunk_uid: "c-1",
          page_number: null,
          section_title: "Overview",
          chunk_index: 0,
          excerpt: "The notes focus on retrieval evaluation.",
        },
      ],
    });
    mockApi.searchDocuments.mockResolvedValue({
      query: "retrieval",
      total_matches: 1,
      results: [
        {
          document_id: uploadedDoc.id,
          display_name: uploadedDoc.display_name,
          file_type: "txt",
          uploaded_at: uploadedDoc.uploaded_at,
          match_count: 1,
          snippets: [
            {
              chunk_uid: "c-1",
              page_number: null,
              section_title: "Overview",
              chunk_index: 0,
              snippet: "Focus on retrieval evaluation.",
              match_offsets: [{ start: 9, end: 18 }],
            },
          ],
        },
      ],
    });

    render(<App />);

    expect(
      await screen.findByRole("heading", { name: /Welcome to DocuMind/i })
    ).toBeInTheDocument();
    expect(await screen.findByText("AI Provider Ready")).toBeInTheDocument();

    const fileInput = document.getElementById("document-upload-input") as HTMLInputElement;
    const file = new File(["Notes text"], "research-notes.txt", { type: "text/plain" });
    fireEvent.change(fileInput, { target: { files: [file] } });

    const openWorkspaceButton = await screen.findByRole("button", {
      name: "Open Workspace",
    });
    expect(openWorkspaceButton).toBeInTheDocument();

    fireEvent.click(openWorkspaceButton);
    expect(
      await screen.findByRole("heading", { name: "research-notes.txt" })
    ).toBeInTheDocument();

    // Tab 1: Generate Summary
    fireEvent.click(screen.getByRole("button", { name: "Generate Summary" }));
    expect(
      await screen.findByText("Concise executive summary of research notes.")
    ).toBeInTheDocument();

    // Tab 2: Ask Questions
    fireEvent.click(screen.getByRole("tab", { name: /2\. Ask Questions/i }));
    fireEvent.change(screen.getByLabelText("Ask a question"), {
      target: { value: "What is the main focus?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("Source References (1)")).toBeInTheDocument();

    // Tab 3: Search Within Document
    fireEvent.click(screen.getByRole("tab", { name: /3\. Search Within Document/i }));
    fireEvent.change(screen.getByLabelText("Search documents"), {
      target: { value: "retrieval" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(
      await screen.findByText("retrieval", { selector: "mark.search-highlight" })
    ).toBeInTheDocument();
  });

  it("supports My Documents navigation, keyword search, and deletion", async () => {
    mockApi.deleteDocument.mockResolvedValue(undefined);
    mockApi.searchDocuments.mockResolvedValue({
      query: "architecture",
      total_matches: 1,
      results: [
        {
          document_id: baseDoc.id,
          display_name: baseDoc.display_name,
          file_type: "pdf",
          uploaded_at: baseDoc.uploaded_at,
          match_count: 1,
          snippets: [
            {
              chunk_uid: "c-10",
              page_number: 2,
              section_title: null,
              chunk_index: 1,
              snippet: "Layered architecture overview.",
              match_offsets: [{ start: 8, end: 20 }],
            },
          ],
        },
      ],
    });

    render(<App />);
    await screen.findByRole("heading", { name: /Welcome to DocuMind/i });

    fireEvent.click(screen.getByRole("button", { name: /My Documents/i }));
    expect(await screen.findByRole("heading", { name: "My Documents" })).toBeInTheDocument();
    expect(screen.getByText("project-brief.pdf")).toBeInTheDocument();

    // Keyword search across library
    fireEvent.change(screen.getByLabelText("Search documents"), {
      target: { value: "architecture" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    expect(await screen.findByText(/1 match$/i)).toBeInTheDocument();

    // Delete from My Documents
    fireEvent.click(screen.getByRole("button", { name: "Delete project-brief.pdf" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm Delete" }));

    await waitFor(() => {
      expect(mockApi.deleteDocument).toHaveBeenCalledWith("doc-1");
      expect(screen.queryByText("project-brief.pdf")).not.toBeInTheDocument();
    });
  });

  it("supports AI Assistant chat and shows insufficient-information guidance cleanly", async () => {
    mockApi.askDocumentQuestion.mockResolvedValue({
      document_id: baseDoc.id,
      document_name: baseDoc.display_name,
      question: "What is the CEO's phone number?",
      answer: "The uploaded document does not mention a phone number for the CEO.",
      sufficient_information: false,
      citations: [],
    });

    render(<App />);
    await screen.findByRole("heading", { name: /Welcome to DocuMind/i });

    fireEvent.click(screen.getByRole("button", { name: /^AI Assistant$/i }));
    expect(await screen.findByRole("heading", { name: "AI Assistant" })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Ask a question"), {
      target: { value: "What is the CEO's phone number?" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Ask" }));

    expect(
      await screen.findByText("The uploaded document does not mention a phone number for the CEO.")
    ).toBeInTheDocument();
    expect(screen.getByText(/DocuMind AI • Insufficient context/i)).toBeInTheDocument();
  });

  it("handles unconfigured AI gracefully, disables AI actions, and links to Settings", async () => {
    mockApi.getHealth.mockResolvedValue({
      status: "ok",
      database: "ok",
      storage: "ok",
      ai_configured: false,
    });

    render(<App />);
    await screen.findByRole("heading", { name: /Welcome to DocuMind/i });

    // Non-intrusive sidebar AI indicator
    expect(await screen.findByText("AI Not Configured")).toBeInTheDocument();
    expect(
      screen.getByText(/Uploads & keyword search remain active\./i)
    ).toBeInTheDocument();

    // AI Assistant shows unavailable notice and disabled Ask button
    fireEvent.click(screen.getByRole("button", { name: /^AI Assistant$/i }));
    expect(await screen.findByText(/AI Assistant is paused\./i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ask" })).toBeDisabled();

    // Clicking Configure in Settings navigates to Settings
    fireEvent.click(screen.getAllByRole("button", { name: "Configure in Settings" })[0]);
    expect(
      await screen.findByRole("heading", { name: /Settings & AI Configuration/i })
    ).toBeInTheDocument();
    expect(
      screen.getByText(/No AI API key detected in local configuration\./i)
    ).toBeInTheDocument();
  });
});
