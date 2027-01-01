import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { intelligenceApi } from "@/api/intelligenceApi";
import { ticketsApi } from "@/api/ticketsApi";
import { AuthContext, type AuthContextValue } from "@/auth/AuthContext";
import { ToastProvider } from "@/hooks/useToast";
import { IntelligenceStudioPage } from "@/pages/IntelligenceStudioPage";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type {
  IntelligenceOverviewResponse,
  IntelligenceResponse,
} from "@/types/intelligence";
import type { TicketResponse } from "@/types/ticket";

vi.mock("@/api/intelligenceApi", () => ({
  intelligenceApi: {
    overview: vi.fn(),
    analyze: vi.fn(),
    discoverIncidents: vi.fn(),
  },
}));

vi.mock("@/api/ticketsApi", () => ({
  ticketsApi: {
    list: vi.fn(),
    update: vi.fn(),
  },
}));

const mockedIntelApi = vi.mocked(intelligenceApi);
const mockedTicketsApi = vi.mocked(ticketsApi);
const nowIso = new Date().toISOString();

const sampleOverview: IntelligenceOverviewResponse = {
  models: [
    {
      key: "queue_classifier",
      name: "Queue Classifier",
      task: "Ticket category / queue prediction",
      model_name: "tfidf_linear_svc_balanced",
      available: true,
      confidence_supported: false,
      status_detail: "Artifact present (loads lazily on first request)",
      notes: "No calibrated confidence.",
    },
    {
      key: "rag_assistant",
      name: "RAG Resolution Assistant",
      task: "Grounded answer generation",
      model_name: "gpt-4o-mini",
      available: false,
      confidence_supported: false,
      status_detail: "LLM_API_KEY not configured on backend",
      notes: null,
    },
  ],
  tickets: {
    total: 10,
    open: 4,
    in_progress: 2,
    resolved: 3,
    closed: 1,
    recent_7d_count: 5,
    unassigned_to_incident_count: 7,
    resolution_rate_pct: 40.0,
    by_queue: [{ label: "IT Support", count: 6 }],
    by_priority: [{ label: "high", count: 5 }],
    by_sentiment: [{ label: "negative", count: 4 }],
    by_language: [{ label: "en", count: 10 }],
  },
  incidents: {
    total: 2,
    open: 1,
    investigating: 1,
    resolved: 0,
    closed: 0,
    discovered_cluster_count: 1,
  },
  knowledge: {
    total_documents: 3,
    total_chunks: 12,
    by_source_type: [{ label: "knowledge_document", count: 12 }],
  },
  customer_intelligence: {
    top_customers: [
      { customer_id: 7, total_tickets: 5, open_tickets: 2, resolved_tickets: 3 },
    ],
    agent_workload: [
      { agent_id: 2, assigned_tickets: 4, active_tickets: 2, resolved_tickets: 2 },
    ],
    recurring_subjects: [{ subject: "VPN outage", count: 3 }],
  },
  retrieval_telemetry_available: false,
  dataset_limitations: [
    "No query-level AI or retrieval telemetry table exists yet.",
  ],
};

const sampleTicket: TicketResponse = {
  id: 42,
  subject: "VPN outage in Berlin",
  description: "Unable to connect since 09:00 UTC.",
  status: "open",
  priority: "medium",
  queue: null,
  language: "en",
  sentiment: null,
  resolution: null,
  created_by_id: 7,
  assigned_to_id: 2,
  incident_id: null,
  created_at: nowIso,
  updated_at: nowIso,
};

const sampleAnalysis: IntelligenceResponse = {
  query: "VPN outage in Berlin Unable to connect since 09:00 UTC.",
  predicted_queue: {
    predicted_queue: "IT Support",
    model_name: "tfidf_linear_svc_balanced",
    artifact_id: "queue_tfidf_linear_svc_balanced.joblib",
    confidence: null,
  },
  predicted_priority: {
    predicted_priority: "high",
    model_name: "priority_tfidf_linear_svc_balanced",
    artifact_id: "priority_tfidf_linear_svc.joblib",
    confidence: null,
  },
  predicted_sentiment: {
    predicted_sentiment: "negative",
    probabilities: { positive: 0.05, neutral: 0.15, negative: 0.8 },
    model_name: "lxyuan/distilbert-base-multilingual-cased-sentiments-student",
  },
  similar_tickets: [
    {
      record_id: 1001,
      subject: "Corporate VPN disconnect",
      body: "User dropped repeatedly.",
      similarity_score: 0.84,
      queue: "IT Support",
      priority: "high",
      language: "en",
      resolution: "Renewed client certificate.",
    },
  ],
  related_incidents: [
    {
      incident_id: 5,
      title: "EU VPN Gateway Flap",
      status: "investigating",
      severity: "high",
      similarity_score: 0.79,
    },
  ],
  generated_answer: "Historical evidence [Source 1] suggests renewing the VPN certificate.",
  retrieved_sources: [
    {
      source_type: "ticket_resolution",
      source_id: 1001,
      similarity_score: 0.84,
      excerpt: "Renewed client certificate.",
    },
  ],
  component_status: {
    queue: { status: "success", error_category: null, detail: null },
    priority: { status: "success", error_category: null, detail: null },
    sentiment: { status: "success", error_category: null, detail: null },
    similar_tickets: { status: "success", error_category: null, detail: null },
    rag: { status: "success", error_category: null, detail: null },
    related_incidents: { status: "success", error_category: null, detail: null },
  },
  partial_failure: false,
};

function renderStudio(role: UserResponse["role"] = "admin", userId = 1) {
  const user: UserResponse = {
    id: userId,
    full_name: "Morgan Intel",
    email: "morgan@example.com",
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
          <IntelligenceStudioPage />
        </MemoryRouter>
      </AuthContext.Provider>
    </ToastProvider>,
  );
}

describe("IntelligenceStudioPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedIntelApi.overview.mockResolvedValue(sampleOverview);
    mockedTicketsApi.list.mockResolvedValue([sampleTicket]);
  });

  it("blocks customer users without calling intelligence endpoints", () => {
    renderStudio("customer");

    expect(
      screen.getByText(/restricted to support agents & administrators/i),
    ).toBeInTheDocument();
    expect(mockedIntelApi.overview).not.toHaveBeenCalled();
    expect(mockedTicketsApi.list).not.toHaveBeenCalled();
  });

  it("renders model availability, real insights, and honest telemetry unavailable notice", async () => {
    renderStudio("agent", 2);

    expect(await screen.findByText("Queue Classifier")).toBeInTheDocument();
    expect(screen.getByText("RAG Resolution Assistant")).toBeInTheDocument();
    expect(screen.getByText("1/2 capabilities ready")).toBeInTheDocument();
    expect(screen.getByText("Query telemetry not persisted yet")).toBeInTheDocument();
    expect(screen.getAllByText("Unavailable")).toHaveLength(2);

    // Never auto-runs DBSCAN incident discovery on load
    expect(mockedIntelApi.discoverIncidents).not.toHaveBeenCalled();
  });

  it("analyzes a ticket, handles partial output/confidence honestly, and applies manual override without changing status", async () => {
    const user = userEvent.setup();
    mockedIntelApi.analyze.mockResolvedValue(sampleAnalysis);
    mockedTicketsApi.update.mockResolvedValue({
      ...sampleTicket,
      queue: "IT Support",
      priority: "high",
    });

    renderStudio("admin", 1);
    await user.click(screen.getByRole("tab", { name: /ticket intelligence/i }));

    await screen.findByRole("option", { name: /#42/i });
    await user.selectOptions(
      screen.getByLabelText(/load existing ticket/i),
      "42",
    );
    await user.click(screen.getByRole("button", { name: /analyze ticket/i }));

    expect(
      await screen.findByText(/not calibrated \(linearsvc margin omitted\)/i),
    ).toBeInTheDocument();
    expect(screen.getAllByText("IT Support").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("80.0%")).toBeInTheDocument(); // real softmax sentiment
    expect(
      screen.getAllByText(/renewed client certificate/i).length,
    ).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/EU VPN Gateway Flap/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /apply classification/i }));

    await waitFor(() => {
      expect(mockedTicketsApi.update).toHaveBeenCalledWith(42, {
        queue: "IT Support",
        priority: "high",
      });
    });
  });

  it("shows Customer Intelligence tab with anonymized IDs and recurring issues", async () => {
    const user = userEvent.setup();
    renderStudio("agent", 2);

    await screen.findByText("Queue Classifier");
    await user.click(screen.getByRole("tab", { name: /customer intelligence/i }));

    expect(await screen.findByText("VPN outage")).toBeInTheDocument();
    expect(screen.getByText("User #7")).toBeInTheDocument();
    expect(screen.getByText("Agent #2")).toBeInTheDocument();
    expect(screen.getByText("40.0%")).toBeInTheDocument();
  });

  it("restricts DBSCAN discovery execution to admins and displays results", async () => {
    const user = userEvent.setup();
    mockedIntelApi.discoverIncidents.mockResolvedValue({
      tickets_processed: 7,
      clusters_discovered: 1,
      incidents_created: 1,
      noise_ticket_count: 2,
      eps: 0.25,
      min_samples: 5,
      min_cluster_size: 5,
      model_name: "paraphrase-multilingual-MiniLM-L12-v2",
      incidents: [
        {
          incident_id: 99,
          cluster_label: 0,
          title: "Recurring Issue: VPN outage",
          ticket_count: 5,
          ticket_ids: [1, 2, 3, 4, 5],
        },
      ],
    });

    const { unmount } = renderStudio("agent", 2);
    await screen.findByText("Queue Classifier");
    await user.click(screen.getByRole("tab", { name: /incident discovery/i }));
    expect(
      screen.getByText(/administrator permission is required/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /run incident discovery/i }),
    ).not.toBeInTheDocument();
    unmount();

    renderStudio("admin", 1);
    await screen.findByText("Queue Classifier");
    await user.click(screen.getByRole("tab", { name: /incident discovery/i }));
    await user.click(screen.getByRole("button", { name: /run incident discovery/i }));

    expect(
      await screen.findByText(/incident #99: recurring issue: vpn outage/i),
    ).toBeInTheDocument();
    expect(screen.getByText("Ticket IDs: #1, #2, #3, #4, #5")).toBeInTheDocument();
  });

  it("displays overview error state with retry", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 500,
      message: "Database unavailable.",
      isNetworkError: false,
    };
    mockedIntelApi.overview
      .mockRejectedValueOnce(apiErr)
      .mockResolvedValueOnce(sampleOverview);

    renderStudio("admin", 1);
    expect(await screen.findByText("Database unavailable.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /retry/i }));
    expect(await screen.findByText("Queue Classifier")).toBeInTheDocument();
  });
});
