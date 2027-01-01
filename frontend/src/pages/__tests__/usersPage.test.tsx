import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { usersApi } from "@/api/usersApi";
import { AuthContext, type AuthContextValue } from "@/auth/AuthContext";
import { ToastProvider } from "@/hooks/useToast";
import { UsersPage } from "@/pages/UsersPage";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";

vi.mock("@/api/usersApi", () => ({
  usersApi: {
    list: vi.fn(),
    getById: vi.fn(),
    updateRole: vi.fn(),
    updateStatus: vi.fn(),
  },
}));

const mockedUsersApi = vi.mocked(usersApi);
const nowIso = new Date().toISOString();

const adminUser: UserResponse = {
  id: 1,
  full_name: "Root Admin",
  email: "admin@example.com",
  role: "admin",
  is_active: true,
  is_email_verified: true,
  email_verified_at: nowIso,
  created_at: nowIso,
  updated_at: nowIso,
};

const agentUser: UserResponse = {
  id: 2,
  full_name: "Dana Agent",
  email: "dana@example.com",
  role: "agent",
  is_active: true,
  is_email_verified: true,
  email_verified_at: nowIso,
  created_at: nowIso,
  updated_at: nowIso,
};

function renderUsersPage(role: UserResponse["role"] = "admin") {
  const user: UserResponse = { ...adminUser, role };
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
          <UsersPage />
        </MemoryRouter>
      </AuthContext.Provider>
    </ToastProvider>,
  );
}

describe("UsersPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockedUsersApi.list.mockResolvedValue({
      items: [adminUser, agentUser],
      total: 2,
    });
    mockedUsersApi.updateRole.mockResolvedValue({
      ...agentUser,
      role: "admin",
    });
    mockedUsersApi.updateStatus.mockResolvedValue({
      ...agentUser,
      is_active: false,
    });
  });

  it("blocks non-admin users without calling usersApi", () => {
    renderUsersPage("agent");
    expect(screen.getByText("Administrator Access Required")).toBeInTheDocument();
    expect(mockedUsersApi.list).not.toHaveBeenCalled();
  });

  it("renders users, disables self controls, and supports search filtering", async () => {
    const user = userEvent.setup();
    renderUsersPage("admin");

    expect(await screen.findByText("Dana Agent")).toBeInTheDocument();
    expect(screen.getByText("You")).toBeInTheDocument();
    expect(
      screen.getByRole("combobox", { name: /change role for root admin/i }),
    ).toBeDisabled();
    expect(
      screen.getByRole("button", { name: /deactivate root admin/i }),
    ).toBeDisabled();

    await user.type(
      screen.getByRole("searchbox", { name: /search users/i }),
      "dana",
    );
    await waitFor(
      () => {
        expect(mockedUsersApi.list).toHaveBeenLastCalledWith({
          skip: 0,
          limit: 20,
          q: "dana",
          role: undefined,
          is_active: undefined,
        });
      },
      { timeout: 1500 },
    );
  });

  it("confirms and updates user role and account status", async () => {
    const user = userEvent.setup();
    renderUsersPage("admin");

    await screen.findByText("Dana Agent");
    await user.selectOptions(
      screen.getByRole("combobox", { name: /change role for dana agent/i }),
      "admin",
    );
    expect(screen.getByText("Confirm Role Change")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^confirm$/i }));

    await waitFor(() => {
      expect(mockedUsersApi.updateRole).toHaveBeenCalledWith(2, "admin");
    });

    await user.click(
      screen.getByRole("button", { name: /deactivate dana agent/i }),
    );
    expect(screen.getByText("Deactivate User Account")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^confirm$/i }));

    await waitFor(() => {
      expect(mockedUsersApi.updateStatus).toHaveBeenCalledWith(2, false);
    });
  });

  it("shows friendly error state with retry on API failure", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 500,
      message: "Database error occurred.",
      isNetworkError: false,
    };
    mockedUsersApi.list
      .mockRejectedValueOnce(apiErr)
      .mockResolvedValueOnce({ items: [adminUser, agentUser], total: 2 });

    renderUsersPage("admin");
    expect(await screen.findByText("Failed to load users")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /try again/i }));
    expect(await screen.findByText("Dana Agent")).toBeInTheDocument();
  });
});
