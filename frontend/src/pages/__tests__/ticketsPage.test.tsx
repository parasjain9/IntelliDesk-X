import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ticketsApi } from "@/api/ticketsApi";
import { usersApi } from "@/api/usersApi";
import { AuthContext, type AuthContextValue } from "@/auth/AuthContext";
import { ToastProvider } from "@/hooks/useToast";
import { TicketsPage } from "@/pages/TicketsPage";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type { TicketResponse, TicketSummaryResponse } from "@/types/ticket";

vi.mock("@/api/ticketsApi", () => ({
  ticketsApi: {
    list: vi.fn(),
    listWithTotal: vi.fn(),
    summary: vi.fn(),
    getById: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    remove: vi.fn(),
    assign: vi.fn(),
  },
}));

vi.mock("@/api/usersApi", () => ({
  usersApi: {
    list: vi.fn(),
  },
}));

const mockedTicketsApi = vi.mocked(ticketsApi);
const mockedUsersApi = vi.mocked(usersApi);
const nowIso = new Date().toISOString();

const sampleSummary: TicketSummaryResponse = {
  total: 25,
  open: 10,
  in_progress: 6,
  resolved: 7,
  closed: 2,
};

const sampleTickets: TicketResponse[] = [
  {
    id: 101,
    subject: "Invoice PDF export fails",
    description: "Download returns HTTP 500 for monthly invoices.",
    status: "open",
    priority: "high",
    queue: "Billing and Payments",
    language: "en",
    sentiment: "negative",
    resolution: null,
    created_by_id: 2,
    assigned_to_id: 1,
    incident_id: 12,
    created_at: nowIso,
    updated_at: nowIso,
  },
  {
    id: 102,
    subject: "VPN split tunnel latency",
    description: "EU engineers report slow DNS resolution.",
    status: "in_progress",
    priority: "medium",
    queue: "IT Support",
    language: "en",
    sentiment: "neutral",
    resolution: null,
    created_by_id: 3,
    assigned_to_id: 99,
    incident_id: null,
    created_at: nowIso,
    updated_at: nowIso,
  },
];

function renderTicketsPage(role: UserResponse["role"] = "admin", userId = 1) {
  const user: UserResponse = {
    id: userId,
    full_name: "Jordan Lee",
    email: "jordan@example.com",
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
          <TicketsPage />
        </MemoryRouter>
      </AuthContext.Provider>
    </ToastProvider>,
  );
}

describe("TicketsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedTicketsApi.summary.mockResolvedValue(sampleSummary);
    mockedTicketsApi.listWithTotal.mockResolvedValue({
      items: sampleTickets,
      total: 25,
    });
    mockedUsersApi.list.mockResolvedValue({
      items: [
        {
          id: 99,
          full_name: "Casey Agent",
          email: "casey@example.com",
          role: "agent",
          is_active: true,
          is_email_verified: true,
          email_verified_at: nowIso,
          created_at: nowIso,
          updated_at: nowIso,
        },
      ],
      total: 1,
    });
  });

  it("renders summary cards, ticket rows, and server-side pagination", async () => {
    const user = userEvent.setup();
    renderTicketsPage("admin");

    expect(await screen.findByText("Invoice PDF export fails")).toBeInTheDocument();
    expect(screen.getByText("VPN split tunnel latency")).toBeInTheDocument();

    const summarySection = screen.getByRole("region", { name: /ticket summary/i });
    expect(within(summarySection).getByText("25")).toBeInTheDocument();
    expect(within(summarySection).getByText("10")).toBeInTheDocument();
    expect(within(summarySection).getByText("6")).toBeInTheDocument();
    expect(within(summarySection).getByText("7")).toBeInTheDocument();
    expect(within(summarySection).getByText("2 closed")).toBeInTheDocument();

    expect(screen.getByText("Showing 1–2 of 25")).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /next/i }));

    await waitFor(() => {
      expect(mockedTicketsApi.listWithTotal).toHaveBeenCalledWith(
        expect.objectContaining({ skip: 20, limit: 20 }),
      );
    });
  });

  it("applies search and status/priority/queue filters to API queries", async () => {
    const user = userEvent.setup();
    renderTicketsPage("admin");

    await screen.findByText("Invoice PDF export fails");

    await user.selectOptions(
      screen.getByRole("combobox", { name: /filter by status/i }),
      "open",
    );
    await user.selectOptions(
      screen.getByRole("combobox", { name: /filter by priority/i }),
      "high",
    );
    await user.type(
      screen.getByRole("combobox", { name: /filter by queue/i }),
      "Billing",
    );
    await user.type(
      screen.getByRole("searchbox", { name: /search tickets/i }),
      "invoice",
    );

    await waitFor(
      () => {
        expect(mockedTicketsApi.listWithTotal).toHaveBeenLastCalledWith({
          skip: 0,
          limit: 20,
          status: "open",
          priority: "high",
          queue: "Billing",
          q: "invoice",
        });
      },
      { timeout: 1500 },
    );

    await user.click(screen.getByRole("button", { name: /clear filters/i }));

    await waitFor(() => {
      expect(mockedTicketsApi.listWithTotal).toHaveBeenLastCalledWith({
        skip: 0,
        limit: 20,
        status: undefined,
        priority: undefined,
        queue: undefined,
        q: undefined,
      });
    });
  });

  it("validates and creates a new ticket via modal", async () => {
    const user = userEvent.setup();
    const createdTicket: TicketResponse = {
      ...sampleTickets[0],
      id: 205,
      subject: "SAML login loop",
      description: "Users redirected back to login repeatedly.",
    };
    mockedTicketsApi.create.mockResolvedValue(createdTicket);

    renderTicketsPage("customer", 2);
    await screen.findByText("Invoice PDF export fails");

    await user.click(screen.getByRole("button", { name: /new ticket/i }));
    const dialog = screen.getByRole("dialog");

    // Submit empty form to trigger validation
    await user.click(within(dialog).getByRole("button", { name: /create ticket/i }));
    expect(within(dialog).getByText("Subject is required.")).toBeInTheDocument();
    expect(within(dialog).getByText("Description is required.")).toBeInTheDocument();
    expect(mockedTicketsApi.create).not.toHaveBeenCalled();

    await user.type(within(dialog).getByLabelText(/subject/i), "SAML login loop");
    await user.type(
      within(dialog).getByLabelText(/description/i),
      "Users redirected back to login repeatedly.",
    );
    await user.selectOptions(within(dialog).getByLabelText(/priority/i), "urgent");
    await user.type(
      within(dialog).getByLabelText(/queue/i),
      "Technical Support",
    );

    await user.click(within(dialog).getByRole("button", { name: /create ticket/i }));

    await waitFor(() => {
      expect(mockedTicketsApi.create).toHaveBeenCalledWith({
        subject: "SAML login loop",
        description: "Users redirected back to login repeatedly.",
        priority: "urgent",
        queue: "Technical Support",
        language: "en",
      });
    });

    await waitFor(() => {
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });
    expect(mockedTicketsApi.summary).toHaveBeenCalledTimes(2);
  });

  it("allows admins to update and delete a ticket from the detail panel", async () => {
    const user = userEvent.setup();
    mockedTicketsApi.update.mockResolvedValue({
      ...sampleTickets[0],
      status: "resolved",
      resolution: "Patched PDF font loader.",
    });
    mockedTicketsApi.remove.mockResolvedValue();

    renderTicketsPage("admin", 1);
    await user.click(await screen.findByText("Invoice PDF export fails"));

    const dialog = screen.getByRole("dialog");
    await user.selectOptions(within(dialog).getByLabelText(/^status$/i), "resolved");
    await user.type(
      within(dialog).getByLabelText(/resolution notes/i),
      "Patched PDF font loader.",
    );
    await user.click(within(dialog).getByRole("button", { name: /save changes/i }));

    await waitFor(() => {
      expect(mockedTicketsApi.update).toHaveBeenCalledWith(101, {
        status: "resolved",
        priority: "high",
        queue: "Billing and Payments",
        resolution: "Patched PDF font loader.",
      });
    });

    await user.click(within(dialog).getByRole("button", { name: /delete ticket/i }));
    await user.click(within(dialog).getByRole("button", { name: /confirm delete/i }));

    await waitFor(() => {
      expect(mockedTicketsApi.remove).toHaveBeenCalledWith(101);
    });
  });

  it("enforces RBAC read-only and assigned-agent edit permissions in detail panel", async () => {
    const user = userEvent.setup();

    // Agent #1 is assigned to ticket #101 (can edit, cannot delete)
    const { unmount } = renderTicketsPage("agent", 1);
    await user.click(await screen.findByText("Invoice PDF export fails"));
    let dialog = screen.getByRole("dialog");
    expect(within(dialog).getByRole("button", { name: /save changes/i })).toBeInTheDocument();
    expect(within(dialog).queryByRole("button", { name: /delete ticket/i })).not.toBeInTheDocument();

    // Ticket #102 is assigned to Agent #99 -> read-only for Agent #1
    await user.click(within(dialog).getByRole("button", { name: /close ticket details/i }));
    await user.click(screen.getByText("VPN split tunnel latency"));
    dialog = screen.getByRole("dialog");
    expect(within(dialog).queryByRole("button", { name: /save changes/i })).not.toBeInTheDocument();
    expect(within(dialog).getByText(/only update tickets assigned directly to them/i)).toBeInTheDocument();
    unmount();

    // Customer -> strictly read-only
    renderTicketsPage("customer", 2);
    await user.click(await screen.findByText("Invoice PDF export fails"));
    dialog = screen.getByRole("dialog");
    expect(within(dialog).queryByRole("button", { name: /save changes/i })).not.toBeInTheDocument();
    expect(within(dialog).queryByRole("button", { name: /delete ticket/i })).not.toBeInTheDocument();
    expect(within(dialog).getByText(/read-only view\. support agents or administrators/i)).toBeInTheDocument();
  });

  it("shows error state with retry and recovers cleanly", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 500,
      message: "Database unavailable.",
      isNetworkError: false,
    };
    mockedTicketsApi.listWithTotal
      .mockRejectedValueOnce(apiErr)
      .mockResolvedValueOnce({ items: sampleTickets, total: 2 });

    renderTicketsPage("admin");

    expect(await screen.findByText("Failed to load tickets")).toBeInTheDocument();
    expect(screen.getByText("Database unavailable.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /try again/i }));
    expect(await screen.findByText("Invoice PDF export fails")).toBeInTheDocument();
  });

  it("allows admins to reassign and unassign tickets from the detail panel", async () => {
    const user = userEvent.setup();
    mockedTicketsApi.assign
      .mockResolvedValueOnce({ ...sampleTickets[0], assigned_to_id: 99 })
      .mockResolvedValueOnce({ ...sampleTickets[0], assigned_to_id: null });

    renderTicketsPage("admin", 1);
    await user.click(await screen.findByText("Invoice PDF export fails"));

    const dialog = screen.getByRole("dialog");
    await within(dialog).findByRole("option", { name: /casey agent/i });
    await user.selectOptions(
      within(dialog).getByRole("combobox", { name: /assign agent/i }),
      "99",
    );
    await user.click(within(dialog).getByRole("button", { name: /save assignment/i }));

    await waitFor(() => {
      expect(mockedTicketsApi.assign).toHaveBeenCalledWith(101, 99);
    });

    await user.selectOptions(
      within(dialog).getByRole("combobox", { name: /assign agent/i }),
      "",
    );
    await user.click(within(dialog).getByRole("button", { name: /^unassign$/i }));

    await waitFor(() => {
      expect(mockedTicketsApi.assign).toHaveBeenCalledWith(101, null);
    });
  });
});
