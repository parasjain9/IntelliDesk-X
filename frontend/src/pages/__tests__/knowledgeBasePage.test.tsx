import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { knowledgeApi } from "@/api/knowledgeApi";
import { AuthContext, type AuthContextValue } from "@/auth/AuthContext";
import { ToastProvider } from "@/hooks/useToast";
import { KnowledgeBasePage } from "@/pages/KnowledgeBasePage";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type {
  KnowledgeDocumentDetailResponse,
  KnowledgeDocumentResponse,
  KnowledgeSummaryResponse,
} from "@/types/knowledge";

vi.mock("@/api/knowledgeApi", () => ({
  knowledgeApi: {
    summary: vi.fn(),
    listDocuments: vi.fn(),
    getDocument: vi.fn(),
    uploadDocument: vi.fn(),
    retryIngestion: vi.fn(),
    deleteDocument: vi.fn(),
    searchChunks: vi.fn(),
    syncSource: vi.fn(),
    askRag: vi.fn(),
  },
}));

const mockedKnowledgeApi = vi.mocked(knowledgeApi);
const nowIso = new Date().toISOString();

const sampleSummary: KnowledgeSummaryResponse = {
  documents: {
    total: 4,
    queued: 0,
    processing: 0,
    completed: 3,
    failed: 1,
  },
  chunks: {
    total: 12,
    knowledge_document: 7,
    ticket_resolution: 3,
    incident: 2,
  },
  embedding_model: "paraphrase-multilingual-MiniLM-L12-v2",
  embedding_dim: 384,
  llm_configured: true,
  max_file_size_bytes: 1_048_576,
  supported_extensions: [".txt", ".md"],
};

const sampleDocs: KnowledgeDocumentResponse[] = [
  {
    id: 11,
    title: "SSO Troubleshooting Guide",
    filename: "sso-guide.md",
    content_type: "text/markdown",
    file_size_bytes: 2048,
    status: "completed",
    error_message: null,
    chunk_count: 2,
    uploaded_by_id: 1,
    created_at: nowIso,
    updated_at: nowIso,
  },
  {
    id: 12,
    title: "Legacy Runbook",
    filename: "legacy.txt",
    content_type: "text/plain",
    file_size_bytes: 512,
    status: "failed",
    error_message: "Embedding model could not be loaded.",
    chunk_count: 0,
    uploaded_by_id: 1,
    created_at: nowIso,
    updated_at: nowIso,
  },
];

const sampleDetail: KnowledgeDocumentDetailResponse = {
  ...sampleDocs[1],
  content: "Steps to restart legacy sync worker.",
  chunks: [],
};

function renderPage(role: UserResponse["role"] = "admin") {
  const user: UserResponse = {
    id: 1,
    full_name: "Alex Admin",
    email: "alex@example.com",
    role,
    is_active: true,
    is_email_verified: true,
    email_verified_at: nowIso,
    created_at: nowIso,
    updated_at: nowIso,
  };

  const authValue: AuthContextValue = {
    user,
    token: "test-token",
    isAuthenticated: true,
    isInitializing: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    clearSession: vi.fn(),
    refreshUser: vi.fn(),
  };

  return render(
    <ToastProvider>
      <AuthContext.Provider value={authValue}>
        <MemoryRouter>
          <KnowledgeBasePage />
        </MemoryRouter>
      </AuthContext.Provider>
    </ToastProvider>,
  );
}

describe("KnowledgeBasePage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedKnowledgeApi.summary.mockResolvedValue(sampleSummary);
    mockedKnowledgeApi.listDocuments.mockResolvedValue({
      items: sampleDocs,
      total: 2,
    });
    mockedKnowledgeApi.getDocument.mockResolvedValue(sampleDetail);
  });

  it("blocks customer accounts without calling knowledge endpoints", () => {
    renderPage("customer");

    expect(
      screen.getByText(/restricted to support agents & administrators/i),
    ).toBeInTheDocument();
    expect(mockedKnowledgeApi.summary).not.toHaveBeenCalled();
    expect(mockedKnowledgeApi.listDocuments).not.toHaveBeenCalled();
  });

  it("renders real overview stats, document table, and applies filters", async () => {
    const user = userEvent.setup();
    renderPage("agent");

    expect(await screen.findByText("SSO Troubleshooting Guide")).toBeInTheDocument();
    expect(screen.getByText("Legacy Runbook")).toBeInTheDocument();
    expect(screen.getByText("LLM Configured")).toBeInTheDocument();

    const overview = screen.getByRole("region", { name: /knowledge base overview/i });
    expect(within(overview).getByText("12")).toBeInTheDocument();
    expect(within(overview).getByText(/384-d pgvector/i)).toBeInTheDocument();

    // Agent does not see admin-only controls
    expect(
      screen.queryByRole("button", { name: /upload document/i }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /sync resolutions/i }),
    ).not.toBeInTheDocument();

    await user.selectOptions(
      screen.getByRole("combobox", { name: /filter by status/i }),
      "failed",
    );
    await user.selectOptions(
      screen.getByRole("combobox", { name: /sort documents/i }),
      "title",
    );
    await user.type(
      screen.getByRole("searchbox", { name: /search documents/i }),
      "legacy",
    );

    await waitFor(
      () => {
        expect(mockedKnowledgeApi.listDocuments).toHaveBeenLastCalledWith({
          skip: 0,
          limit: 20,
          status: "failed",
          sort: "title",
          q: "legacy",
        });
      },
      { timeout: 1500 },
    );
  });

  it("validates and uploads a Markdown document as admin", async () => {
    const user = userEvent.setup();
    mockedKnowledgeApi.uploadDocument.mockResolvedValue({
      ...sampleDocs[0],
      id: 15,
      title: "Billing FAQ",
      filename: "billing.md",
    });

    renderPage("admin");
    await screen.findByText("SSO Troubleshooting Guide");

    await user.click(screen.getByRole("button", { name: /upload document/i }));
    const dialog = screen.getByRole("dialog");

    await user.click(within(dialog).getByRole("button", { name: /upload & index/i }));
    expect(within(dialog).getByText("Title is required.")).toBeInTheDocument();

    await user.type(within(dialog).getByLabelText(/title/i), "Billing FAQ");
    await user.type(within(dialog).getByLabelText(/filename/i), "bad.pdf");
    await user.type(
      within(dialog).getByLabelText(/document content/i),
      "Refund instructions.",
    );
    await user.click(within(dialog).getByRole("button", { name: /upload & index/i }));
    expect(within(dialog).getByText(/must end with \.txt or \.md/i)).toBeInTheDocument();

    const filenameInput = within(dialog).getByLabelText(/filename/i);
    await user.clear(filenameInput);
    await user.type(filenameInput, "billing.md");
    await user.click(within(dialog).getByRole("button", { name: /upload & index/i }));

    await waitFor(() => {
      expect(mockedKnowledgeApi.uploadDocument).toHaveBeenCalledWith({
        title: "Billing FAQ",
        filename: "billing.md",
        content_type: "text/markdown",
        content: "Refund instructions.",
      });
    });
  });

  it("shows failed ingestion banner and supports admin retry and delete confirmation", async () => {
    const user = userEvent.setup();
    mockedKnowledgeApi.retryIngestion.mockResolvedValue({
      ...sampleDocs[1],
      status: "completed",
      chunk_count: 1,
      error_message: null,
    });
    mockedKnowledgeApi.deleteDocument.mockResolvedValue();

    renderPage("admin");
    await user.click(await screen.findByText("Legacy Runbook"));

    const dialog = screen.getByRole("dialog");
    expect(
      await within(dialog).findByText("Embedding model could not be loaded."),
    ).toBeInTheDocument();

    await user.click(within(dialog).getByRole("button", { name: /retry ingestion/i }));
    await waitFor(() => {
      expect(mockedKnowledgeApi.retryIngestion).toHaveBeenCalledWith(12);
    });

    await user.click(within(dialog).getByRole("button", { name: /delete document/i }));
    await user.click(within(dialog).getByRole("button", { name: /confirm delete/i }));
    await waitFor(() => {
      expect(mockedKnowledgeApi.deleteDocument).toHaveBeenCalledWith(12);
    });
  });

  it("handles Ask AI (RAG) grounded answers, citations, and insufficient context", async () => {
    const user = userEvent.setup();
    mockedKnowledgeApi.askRag
      .mockResolvedValueOnce({
        query: "How to fix SSO?",
        answer: "Historical evidence [Source 1] suggests checking the ACS URL.",
        sources: [
          {
            source_type: "knowledge_document",
            source_id: 11,
            similarity_score: 0.88,
            excerpt: "Verify IdP certificate expiry and ACS callback URL.",
          },
        ],
        model_name: "gpt-4o-mini",
        retrieval_count: 1,
        insufficient_context: false,
      })
      .mockResolvedValueOnce({
        query: "Future roadmap?",
        answer: "I do not have sufficient relevant historical context.",
        sources: [],
        model_name: null,
        retrieval_count: 0,
        insufficient_context: true,
      });

    renderPage("agent");
    await user.click(screen.getByRole("tab", { name: /ask ai \(rag\)/i }));

    await user.type(screen.getByLabelText(/question/i), "How to fix SSO?");
    await user.click(screen.getByRole("button", { name: /ask assistant/i }));

    expect(
      await screen.findByText(/checking the ACS URL/i),
    ).toBeInTheDocument();
    expect(screen.getByText("Source 1")).toBeInTheDocument();
    expect(screen.getByText("0.8800 cosine")).toBeInTheDocument();

    const input = screen.getByLabelText(/question/i);
    await user.clear(input);
    await user.type(input, "Future roadmap?");
    await user.click(screen.getByRole("button", { name: /ask assistant/i }));

    expect(
      await screen.findByText("Insufficient Supporting Knowledge"),
    ).toBeInTheDocument();
    expect(screen.getByText("No Matches")).toBeInTheDocument();
  });

  it("runs direct semantic vector search and handles empty results", async () => {
    const user = userEvent.setup();
    mockedKnowledgeApi.searchChunks.mockResolvedValue({
      query: "no match query",
      result_count: 0,
      results: [],
    });

    renderPage("agent");
    await user.click(screen.getByRole("tab", { name: /semantic search/i }));

    await user.type(
      screen.getByRole("searchbox", { name: /semantic search query/i }),
      "no match query",
    );
    await user.click(screen.getByRole("button", { name: /search chunks/i }));

    expect(await screen.findByText("No matching chunks found")).toBeInTheDocument();
  });

  it("shows error state with retry on documents failure", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 500,
      message: "Database error occurred.",
      isNetworkError: false,
    };
    mockedKnowledgeApi.listDocuments
      .mockRejectedValueOnce(apiErr)
      .mockResolvedValueOnce({ items: sampleDocs, total: 2 });

    renderPage("admin");
    expect(await screen.findByText("Failed to load documents")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /try again/i }));
    expect(await screen.findByText("SSO Troubleshooting Guide")).toBeInTheDocument();
  });
});
