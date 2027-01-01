import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { incidentsApi } from "@/api/incidentsApi";
import { ticketsApi } from "@/api/ticketsApi";
import { AuthContext, type AuthContextValue } from "@/auth/AuthContext";
import { ToastProvider } from "@/hooks/useToast";
import { IncidentsPage } from "@/pages/IncidentsPage";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type {
  IncidentDetailResponse,
  IncidentResponse,
  IncidentSummaryResponse,
} from "@/types/incident";
import type { TicketResponse } from "@/types/ticket";

vi.mock("@/api/incidentsApi", () => ({
  incidentsApi: {
    list: vi.fn(),
    listWithTotal: vi.fn(),
    summary: vi.fn(),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    listTickets: vi.fn(),
    linkTicket: vi.fn(),
    unlinkTicket: vi.fn(),
  },
}));

vi.mock("@/api/ticketsApi", () => ({
  ticketsApi: {
    list: vi.fn(),
  },
}));

const mockedIncidentsApi = vi.mocked(incidentsApi);
const mockedTicketsApi = vi.mocked(ticketsApi);
const nowIso = new Date().toISOString();

const sampleSummary: IncidentSummaryResponse = {
  total: 25,
  open: 8,
  investigating: 7,
  resolved: 6,
  closed: 4,
  by_severity: {
    critical: 3,
    high: 9,
    medium: 7,
    low: 4,
    unset: 2,
  },
};

const sampleIncidents: IncidentResponse[] = [
  {
    id: 501,
    title: "EU Checkout Latency Spike",
    description: "Elevated p95 latency across EU edge nodes.",
    status: "investigating",
    severity: "critical",
    cluster_label: 2,
    first_seen_at: nowIso,
    last_seen_at: nowIso,
    created_at: nowIso,
    updated_at: nowIso,
  },
  {
    id: 502,
    title: "SAML Login Timeouts",
    description: "IdP metadata refresh stalled.",
    status: "open",
    severity: "high",
    cluster_label: null,
    first_seen_at: nowIso,
    last_seen_at: nowIso,
    created_at: nowIso,
    updated_at: nowIso,
  },
];

const linkedTicket: TicketResponse = {
  id: 301,
  subject: "Checkout 504 error",
  description: "Failed after 30s timeout.",
  status: "open",
  priority: "urgent",
  queue: "Billing and Payments",
  language: "en",
  sentiment: "negative",
  resolution: null,
  created_by_id: 4,
  assigned_to_id: 2,
  incident_id: 501,
  created_at: nowIso,
  updated_at: nowIso,
};

const unlinkedTicket: TicketResponse = {
  id: 302,
  subject: "Payment retry timeout",
  description: "Same gateway timeout.",
  status: "open",
  priority: "high",
  queue: "Billing and Payments",
  language: "en",
  sentiment: "negative",
  resolution: null,
  created_by_id: 5,
  assigned_to_id: null,
  incident_id: null,
  created_at: nowIso,
  updated_at: nowIso,
};

const sampleDetail: IncidentDetailResponse = {
  ...sampleIncidents[0],
  tickets: [linkedTicket],
};

function renderIncidentsPage(role: UserResponse["role"] = "admin") {
  const user: UserResponse = {
    id: 1,
    full_name: "Taylor Ops",
    email: "taylor@example.com",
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
          <IncidentsPage />
        </MemoryRouter>
      </AuthContext.Provider>
    </ToastProvider>,
  );
}

describe("IncidentsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedIncidentsApi.summary.mockResolvedValue(sampleSummary);
    mockedIncidentsApi.listWithTotal.mockResolvedValue({
      items: sampleIncidents,
      total: 25,
    });
    mockedIncidentsApi.getById.mockResolvedValue(sampleDetail);
    mockedTicketsApi.list.mockResolvedValue([unlinkedTicket]);
  });

  it("blocks customer users without calling incident endpoints", () => {
    renderIncidentsPage("customer");

    expect(
      screen.getByText(/restricted to support agents & administrators/i),
    ).toBeInTheDocument();
    expect(mockedIncidentsApi.summary).not.toHaveBeenCalled();
    expect(mockedIncidentsApi.listWithTotal).not.toHaveBeenCalled();
  });

  it("renders status summary cards, severity breakdown, incidents list, and pagination", async () => {
    const user = userEvent.setup();
    renderIncidentsPage("agent");

    expect(await screen.findByText("EU Checkout Latency Spike")).toBeInTheDocument();
    expect(screen.getByText("SAML Login Timeouts")).toBeInTheDocument();

    const overview = screen.getByRole("region", { name: /incident overview/i });
    expect(within(overview).getByText("25")).toBeInTheDocument();
    expect(within(overview).getByText("8")).toBeInTheDocument();
    expect(within(overview).getAllByText("7")).toHaveLength(2); // Investigating + Medium severity
    expect(within(overview).getByText("6")).toBeInTheDocument();
    expect(within(overview).getAllByText("4")).toHaveLength(2); // Closed + Low severity
    expect(within(overview).getByText("Severity Breakdown")).toBeInTheDocument();
    expect(within(overview).getByRole("img", { name: /critical severity \(3\)/i })).toBeInTheDocument();
    expect(within(overview).getByRole("img", { name: /high severity \(9\)/i })).toBeInTheDocument();

    // Agent does not see New Incident CTA
    expect(
      screen.queryByRole("button", { name: /new incident/i }),
    ).not.toBeInTheDocument();

    expect(screen.getByText("Showing 1–2 of 25")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /next/i }));

    await waitFor(() => {
      expect(mockedIncidentsApi.listWithTotal).toHaveBeenCalledWith(
        expect.objectContaining({ skip: 20, limit: 20 }),
      );
    });
  });

  it("filters incidents by search query, status, and severity", async () => {
    const user = userEvent.setup();
    renderIncidentsPage("admin");

    await screen.findByText("EU Checkout Latency Spike");

    await user.selectOptions(
      screen.getByRole("combobox", { name: /filter by status/i }),
      "investigating",
    );
    await user.selectOptions(
      screen.getByRole("combobox", { name: /filter by severity/i }),
      "critical",
    );
    await user.type(
      screen.getByRole("searchbox", { name: /search incidents/i }),
      "checkout",
    );

    await waitFor(
      () => {
        expect(mockedIncidentsApi.listWithTotal).toHaveBeenLastCalledWith({
          skip: 0,
          limit: 20,
          status: "investigating",
          severity: "critical",
          q: "checkout",
        });
      },
      { timeout: 1500 },
    );

    await user.click(screen.getByRole("button", { name: /clear filters/i }));

    await waitFor(() => {
      expect(mockedIncidentsApi.listWithTotal).toHaveBeenLastCalledWith({
        skip: 0,
        limit: 20,
        status: undefined,
        severity: undefined,
        q: undefined,
      });
    });
  });

  it("validates and creates a new incident as admin", async () => {
    const user = userEvent.setup();
    mockedIncidentsApi.create.mockResolvedValue({
      ...sampleIncidents[0],
      id: 601,
      title: "Redis Failover Event",
      status: "open",
      severity: "high",
    });

    renderIncidentsPage("admin");
    await screen.findByText("EU Checkout Latency Spike");

    await user.click(screen.getByRole("button", { name: /new incident/i }));
    const dialog = screen.getByRole("dialog");

    await user.click(within(dialog).getByRole("button", { name: /create incident/i }));
    expect(within(dialog).getByText("Title is required.")).toBeInTheDocument();
    expect(mockedIncidentsApi.create).not.toHaveBeenCalled();

    await user.type(within(dialog).getByLabelText(/title/i), "Redis Failover Event");
    await user.type(
      within(dialog).getByLabelText(/description/i),
      "Primary replica promoted automatically.",
    );
    await user.selectOptions(within(dialog).getByLabelText(/severity/i), "high");
    await user.click(within(dialog).getByRole("button", { name: /create incident/i }));

    await waitFor(() => {
      expect(mockedIncidentsApi.create).toHaveBeenCalledWith({
        title: "Redis Failover Event",
        description: "Primary replica promoted automatically.",
        status: "open",
        severity: "high",
        cluster_label: null,
        first_seen_at: null,
        last_seen_at: null,
      });
    });

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
  });

  it("supports admin update, ticket link/unlink, and delete confirmation in detail drawer", async () => {
    const user = userEvent.setup();
    mockedIncidentsApi.update.mockResolvedValue({
      ...sampleIncidents[0],
      status: "resolved",
    });
    mockedIncidentsApi.linkTicket.mockResolvedValue({
      ...unlinkedTicket,
      incident_id: 501,
    });
    mockedIncidentsApi.unlinkTicket.mockResolvedValue();
    mockedIncidentsApi.remove.mockResolvedValue();

    renderIncidentsPage("admin");
    await user.click(await screen.findByText("EU Checkout Latency Spike"));

    const dialog = screen.getByRole("dialog");
    expect(await within(dialog).findByText("Checkout 504 error")).toBeInTheDocument();

    // Update status
    await user.selectOptions(within(dialog).getByLabelText(/^status$/i), "resolved");
    await user.click(within(dialog).getByRole("button", { name: /save changes/i }));
    await waitFor(() => {
      expect(mockedIncidentsApi.update).toHaveBeenCalledWith(
        501,
        expect.objectContaining({ status: "resolved" }),
      );
    });

    // Link ticket #302
    await user.type(
      within(dialog).getByLabelText(/ticket id to link/i),
      "302",
    );
    await user.click(within(dialog).getByRole("button", { name: /^link ticket$/i }));
    await waitFor(() => {
      expect(mockedIncidentsApi.linkTicket).toHaveBeenCalledWith(501, 302);
    });
    expect(await within(dialog).findByText("Payment retry timeout")).toBeInTheDocument();

    // Unlink ticket #301
    await user.click(within(dialog).getByRole("button", { name: /unlink ticket #301/i }));
    await waitFor(() => {
      expect(mockedIncidentsApi.unlinkTicket).toHaveBeenCalledWith(501, 301);
    });

    // Delete with confirmation
    await user.click(within(dialog).getByRole("button", { name: /delete incident/i }));
    await user.click(within(dialog).getByRole("button", { name: /confirm delete/i }));
    await waitFor(() => {
      expect(mockedIncidentsApi.remove).toHaveBeenCalledWith(501);
    });
  });

  it("keeps incident detail drawer read-only for agents", async () => {
    const user = userEvent.setup();
    renderIncidentsPage("agent");

    await user.click(await screen.findByText("EU Checkout Latency Spike"));
    const dialog = screen.getByRole("dialog");

    expect(await within(dialog).findByText("Checkout 504 error")).toBeInTheDocument();
    expect(
      within(dialog).queryByRole("button", { name: /save changes/i }),
    ).not.toBeInTheDocument();
    expect(
      within(dialog).queryByRole("button", { name: /delete incident/i }),
    ).not.toBeInTheDocument();
    expect(
      within(dialog).queryByRole("button", { name: /link ticket/i }),
    ).not.toBeInTheDocument();
    expect(
      within(dialog).getByText(/read-only view\. agents can inspect incidents/i),
    ).toBeInTheDocument();
  });

  it("displays error state with retry and recovers cleanly", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 500,
      message: "Database error occurred.",
      isNetworkError: false,
    };
    mockedIncidentsApi.listWithTotal
      .mockRejectedValueOnce(apiErr)
      .mockResolvedValueOnce({ items: sampleIncidents, total: 2 });

    renderIncidentsPage("admin");

    expect(await screen.findByText("Failed to load incidents")).toBeInTheDocument();
    expect(screen.getByText("Database error occurred.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /try again/i }));
    expect(await screen.findByText("EU Checkout Latency Spike")).toBeInTheDocument();
  });
});
