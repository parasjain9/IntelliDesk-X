import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { incidentsApi } from "@/api/incidentsApi";
import { systemApi } from "@/api/systemApi";
import { ticketsApi } from "@/api/ticketsApi";
import { AuthContext, type AuthContextValue } from "@/auth/AuthContext";
import { OverviewPage } from "@/pages/OverviewPage";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type { IncidentResponse } from "@/types/incident";
import type { TicketResponse } from "@/types/ticket";

vi.mock("@/api/systemApi", () => ({
  systemApi: { getHealth: vi.fn() },
}));
vi.mock("@/api/ticketsApi", () => ({
  ticketsApi: { list: vi.fn() },
}));
vi.mock("@/api/incidentsApi", () => ({
  incidentsApi: { list: vi.fn() },
}));

const mockedSystemApi = vi.mocked(systemApi);
const mockedTicketsApi = vi.mocked(ticketsApi);
const mockedIncidentsApi = vi.mocked(incidentsApi);

const todayIso = new Date().toISOString();

const sampleTickets: TicketResponse[] = [
  {
    id: 1,
    subject: "Duplicate subscription charge",
    description: "Charged twice",
    status: "open",
    priority: "high",
    queue: "Billing and Payments",
    language: "en",
    sentiment: "negative",
    resolution: null,
    created_by_id: 2,
    assigned_to_id: 1,
    incident_id: 10,
    created_at: todayIso,
    updated_at: todayIso,
  },
  {
    id: 2,
    subject: "SSO redirect timeout",
    description: "Cannot sign in via SAML",
    status: "resolved",
    priority: "medium",
    queue: "Technical Support",
    language: "en",
    sentiment: "neutral",
    resolution: "Updated IdP metadata",
    created_by_id: 3,
    assigned_to_id: 1,
    incident_id: null,
    created_at: todayIso,
    updated_at: todayIso,
  },
];

const sampleIncidents: IncidentResponse[] = [
  {
    id: 10,
    title: "Billing Webhook Retry Spike",
    description: null,
    status: "investigating",
    severity: "critical",
    cluster_label: 1,
    first_seen_at: todayIso,
    last_seen_at: todayIso,
    created_at: todayIso,
    updated_at: todayIso,
  },
];

function renderOverview(role: UserResponse["role"]) {
  const user: UserResponse = {
    id: 1,
    full_name: "Jordan Agent",
    email: "jordan@example.com",
    role,
    is_active: true,
    is_email_verified: true,
    email_verified_at: todayIso,
    created_at: todayIso,
    updated_at: todayIso,
  };
  const authValue: AuthContextValue = {
    user,
    token: "fake-jwt",
    isAuthenticated: true,
    isInitializing: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    clearSession: vi.fn(),
    refreshUser: vi.fn(),
  };

  return render(
    <AuthContext.Provider value={authValue}>
      <MemoryRouter>
        <OverviewPage />
      </MemoryRouter>
    </AuthContext.Provider>,
  );
}

describe("OverviewPage (Dashboard 2.0)", () => {
  it("renders real KPIs, charts, tickets, incidents, and honest AI telemetry state for agents", async () => {
    const user = userEvent.setup();
    mockedSystemApi.getHealth.mockResolvedValueOnce({ status: "healthy" });
    mockedTicketsApi.list.mockResolvedValueOnce(sampleTickets);
    mockedIncidentsApi.list.mockResolvedValueOnce(sampleIncidents);

    renderOverview("agent");

    expect(await screen.findByTestId("kpi-total-tickets")).toHaveTextContent("2");
    expect(screen.getByTestId("kpi-open-incidents")).toHaveTextContent("1");
    expect(screen.getByTestId("kpi-resolved-tickets")).toHaveTextContent("1");
    expect(screen.getByText("50.0%")).toBeInTheDocument();
    expect(screen.getByTestId("kpi-ai-activity")).toHaveTextContent(
      "No telemetry API",
    );

    expect(screen.getByText("Duplicate subscription charge")).toBeInTheDocument();
    expect(screen.getByText("Billing Webhook Retry Spike")).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /ticket trend over the last 14 days/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("img", { name: /ticket status distribution chart/i }),
    ).toBeInTheDocument();

    // Switch trend range from 14D to 30D.
    await user.click(screen.getByRole("button", { name: "30D" }));
    expect(
      screen.getByRole("img", { name: /ticket trend over the last 30 days/i }),
    ).toBeInTheDocument();
  });

  it("hides incidents API calls and displays restricted state for customers", async () => {
    mockedSystemApi.getHealth.mockResolvedValueOnce({ status: "healthy" });
    mockedTicketsApi.list.mockResolvedValueOnce([sampleTickets[0]]);

    renderOverview("customer");

    expect(await screen.findByTestId("kpi-total-tickets")).toHaveTextContent("1");
    expect(screen.getByTestId("kpi-open-incidents")).toHaveTextContent(
      "Restricted",
    );
    expect(mockedIncidentsApi.list).not.toHaveBeenCalled();
  });

  it("renders honest empty states when backend returns no records", async () => {
    mockedSystemApi.getHealth.mockResolvedValueOnce({ status: "healthy" });
    mockedTicketsApi.list.mockResolvedValueOnce([]);
    mockedIncidentsApi.list.mockResolvedValueOnce([]);

    renderOverview("admin");

    expect(await screen.findByText("No tickets found yet")).toBeInTheDocument();
    expect(screen.getByText("No incidents recorded")).toBeInTheDocument();
    expect(screen.getByText("No tickets to visualize")).toBeInTheDocument();
  });

  it("displays error state and retries when ticket API fails", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 500,
      message: "Backend ticket store unavailable.",
      isNetworkError: false,
    };
    mockedSystemApi.getHealth.mockResolvedValue({ status: "healthy" });
    mockedTicketsApi.list
      .mockRejectedValueOnce(apiErr)
      .mockResolvedValueOnce(sampleTickets);
    mockedIncidentsApi.list.mockResolvedValue([]);

    renderOverview("agent");

    expect(await screen.findByText("Unable to load tickets")).toBeInTheDocument();
    const retryButtons = screen.getAllByRole("button", { name: /retry/i });
    await user.click(retryButtons[0]);

    await waitFor(() => {
      expect(screen.getByTestId("kpi-total-tickets")).toHaveTextContent("2");
    });
  });
});
