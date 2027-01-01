import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { notificationsApi } from "@/api/notificationsApi";
import { AuthContext, type AuthContextValue } from "@/auth/AuthContext";
import { NotificationBell } from "@/components/notifications/NotificationBell";
import { ToastProvider } from "@/hooks/useToast";
import { ActivityCenterPage } from "@/pages/ActivityCenterPage";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type {
  ActivityLogResponse,
  NotificationResponse,
} from "@/types/notification";

vi.mock("@/api/notificationsApi", () => ({
  notificationsApi: {
    list: vi.fn(),
    unreadCount: vi.fn(),
    markRead: vi.fn(),
    markAllRead: vi.fn(),
    listActivity: vi.fn(),
  },
}));

const mockedApi = vi.mocked(notificationsApi);
const nowIso = new Date().toISOString();

const sampleNotifs: NotificationResponse[] = [
  {
    id: 1,
    recipient_id: 2,
    actor_id: 1,
    category: "ticket",
    event_type: "ticket_status_changed",
    title: "Ticket #10 status changed",
    message: "Ticket #10 moved from open to resolved.",
    entity_type: "ticket",
    entity_id: 10,
    is_read: false,
    read_at: null,
    created_at: nowIso,
  },
];

const sampleActivity: ActivityLogResponse[] = [
  {
    id: 99,
    actor_id: 1,
    actor_role: "admin",
    category: "incident",
    action: "incident_created",
    summary: "Incident #5 created (open).",
    entity_type: "incident",
    entity_id: 5,
    event_metadata: { status: "open" },
    created_at: nowIso,
  },
];

function renderWithAuth(
  ui: React.ReactElement,
  role: UserResponse["role"] = "admin",
) {
  const user: UserResponse = {
    id: 2,
    full_name: "Casey User",
    email: "casey@example.com",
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
        <MemoryRouter>{ui}</MemoryRouter>
      </AuthContext.Provider>
    </ToastProvider>,
  );
}

describe("NotificationBell & ActivityCenterPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedApi.unreadCount.mockResolvedValue(1);
    mockedApi.list.mockResolvedValue({ items: sampleNotifs, total: 1 });
    mockedApi.listActivity.mockResolvedValue({ items: sampleActivity, total: 1 });
    mockedApi.markRead.mockResolvedValue({ ...sampleNotifs[0], is_read: true });
    mockedApi.markAllRead.mockResolvedValue(1);
  });

  it("shows unread count on NotificationBell and marks all read from dropdown", async () => {
    const user = userEvent.setup();
    renderWithAuth(<NotificationBell />);

    const bell = await screen.findByRole("button", {
      name: /notifications \(1 unread\)/i,
    });
    await user.click(bell);

    expect(await screen.findByText("Ticket #10 status changed")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /mark all read/i }));

    await waitFor(() => {
      expect(mockedApi.markAllRead).toHaveBeenCalledTimes(1);
    });
  });

  it("renders ActivityCenterPage notifications, mark read, and activity history tab", async () => {
    const user = userEvent.setup();
    renderWithAuth(<ActivityCenterPage />, "admin");

    expect(await screen.findByText("Ticket #10 status changed")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^mark read$/i }));

    await waitFor(() => {
      expect(mockedApi.markRead).toHaveBeenCalledWith(1);
    });

    await user.click(screen.getByRole("tab", { name: /activity history/i }));
    expect(await screen.findByText("Incident #5 created (open).")).toBeInTheDocument();
    expect(screen.getByText(/User #1 \(Admin\)/i)).toBeInTheDocument();
  });

  it("handles notification API errors cleanly with retry", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 500,
      message: "Database error occurred.",
      isNetworkError: false,
    };
    mockedApi.list
      .mockRejectedValueOnce(apiErr)
      .mockResolvedValueOnce({ items: sampleNotifs, total: 1 });

    renderWithAuth(<ActivityCenterPage />, "agent");

    expect(await screen.findByText("Failed to load notifications")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /try again/i }));
    expect(await screen.findByText("Ticket #10 status changed")).toBeInTheDocument();
  });

  it("shows customer-scoped activity note and hides Incident filters", async () => {
    const user = userEvent.setup();
    renderWithAuth(<ActivityCenterPage />, "customer");

    await user.click(screen.getByRole("tab", { name: /activity history/i }));
    expect(
      await screen.findByText(/showing recorded activity for your own tickets only/i),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("option", { name: /^incidents$/i }),
    ).not.toBeInTheDocument();
  });
});
