import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { authApi } from "@/api/authApi";
import { AuthProvider } from "@/auth/AuthContext";
import { ProtectedRoute } from "@/auth/ProtectedRoute";
import { clearAccessToken, getAccessToken, saveAccessToken } from "@/auth/tokenStorage";
import { ToastViewport } from "@/components/ui/Toast";
import { useAuth } from "@/hooks/useAuth";
import { ToastProvider } from "@/hooks/useToast";
import { SettingsPage } from "@/pages/SettingsPage";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";

vi.mock("@/api/authApi", () => ({
  authApi: {
    login: vi.fn(),
    register: vi.fn(),
    verifyEmail: vi.fn(),
    resendVerificationOtp: vi.fn(),
    forgotPassword: vi.fn(),
    resetPassword: vi.fn(),
    me: vi.fn(),
    updateProfile: vi.fn(),
    logout: vi.fn(),
    changePassword: vi.fn(),
  },
}));

const mockedAuthApi = vi.mocked(authApi);

const sampleUser: UserResponse = {
  id: 7,
  full_name: "Sam Support",
  email: "sam@example.com",
  role: "agent",
  is_active: true,
  is_email_verified: true,
  email_verified_at: "2026-12-29T12:00:00Z",
  created_at: "2026-12-29T12:00:00Z",
  updated_at: "2026-12-29T12:00:00Z",
};

function DuplicateLogoutProbe() {
  const { logout } = useAuth();
  return (
    <button
      type="button"
      onClick={() => {
        void Promise.all([logout(), logout()]);
      }}
    >
      Trigger Double Logout
    </button>
  );
}

function renderSettingsApp(withProbe = false) {
  return render(
    <ToastProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={["/settings"]}>
          <Routes>
            <Route path="/login" element={<div>Login Page Screen</div>} />
            <Route
              path="/settings"
              element={
                <ProtectedRoute>
                  {withProbe ? <DuplicateLogoutProbe /> : <SettingsPage />}
                </ProtectedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
        <ToastViewport />
      </AuthProvider>
    </ToastProvider>,
  );
}

describe("Server-side logout & Settings password change", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    clearAccessToken();
    saveAccessToken("active-jwt-token", 1800);
    mockedAuthApi.me.mockResolvedValue(sampleUser);
    mockedAuthApi.logout.mockResolvedValue({
      message: "Signed out successfully. Existing access tokens have been revoked.",
    });
    mockedAuthApi.changePassword.mockResolvedValue({
      message: "Password changed successfully.",
    });
  });

  it("calls POST /api/v1/auth/logout, clears local token, and redirects to login", async () => {
    const user = userEvent.setup();
    renderSettingsApp();

    await screen.findByDisplayValue("Sam Support");
    await user.click(screen.getByRole("button", { name: /sign out all sessions/i }));

    await waitFor(() => {
      expect(mockedAuthApi.logout).toHaveBeenCalledTimes(1);
    });
    expect(getAccessToken()).toBeNull();
    expect(await screen.findByText("Login Page Screen")).toBeInTheDocument();
  });

  it("clears local session and redirects even when backend logout fails", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 500,
      message: "Server temporarily unavailable.",
      isNetworkError: false,
    };
    mockedAuthApi.logout.mockRejectedValueOnce(apiErr);

    renderSettingsApp();
    await screen.findByDisplayValue("Sam Support");
    await user.click(screen.getByRole("button", { name: /sign out all sessions/i }));

    await waitFor(() => {
      expect(mockedAuthApi.logout).toHaveBeenCalledTimes(1);
    });
    expect(getAccessToken()).toBeNull();
    expect(await screen.findByText("Login Page Screen")).toBeInTheDocument();
  });

  it("deduplicates concurrent logout requests so /logout is called only once", async () => {
    const user = userEvent.setup();
    let resolveLogout!: () => void;
    mockedAuthApi.logout.mockImplementationOnce(
      () =>
        new Promise((resolve) => {
          resolveLogout = () => resolve({ message: "ok" });
        }),
    );

    renderSettingsApp(true);
    await user.click(await screen.findByRole("button", { name: /trigger double logout/i }));
    resolveLogout();

    await waitFor(() => {
      expect(mockedAuthApi.logout).toHaveBeenCalledTimes(1);
    });
    expect(getAccessToken()).toBeNull();
    expect(await screen.findByText("Login Page Screen")).toBeInTheDocument();
  });

  it("validates required password fields and confirmation mismatch", async () => {
    const user = userEvent.setup();
    renderSettingsApp();

    await screen.findByDisplayValue("Sam Support");
    await user.click(screen.getByRole("button", { name: /update password/i }));

    expect(screen.getByText("Current password is required.")).toBeInTheDocument();
    expect(screen.getByText("New password is required.")).toBeInTheDocument();
    expect(screen.getByText("Please confirm your new password.")).toBeInTheDocument();
    expect(mockedAuthApi.changePassword).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText(/^current password$/i), "OldPass123!");
    await user.type(screen.getByLabelText(/^new password$/i), "NewPass1234!");
    await user.type(screen.getByLabelText(/^confirm new password$/i), "Mismatch123!");
    await user.click(screen.getByRole("button", { name: /update password/i }));

    expect(
      screen.getByText("New password and confirmation do not match."),
    ).toBeInTheDocument();
    expect(mockedAuthApi.changePassword).not.toHaveBeenCalled();
  });

  it("changes password, clears session without calling /logout, and redirects to login", async () => {
    const user = userEvent.setup();
    renderSettingsApp();

    await screen.findByDisplayValue("Sam Support");
    await user.type(screen.getByLabelText(/^current password$/i), "OldPass123!");
    await user.type(screen.getByLabelText(/^new password$/i), "NewPass1234!");
    await user.type(screen.getByLabelText(/^confirm new password$/i), "NewPass1234!");
    await user.click(screen.getByRole("button", { name: /update password/i }));

    await waitFor(() => {
      expect(mockedAuthApi.changePassword).toHaveBeenCalledWith({
        current_password: "OldPass123!",
        new_password: "NewPass1234!",
      });
    });
    expect(mockedAuthApi.logout).not.toHaveBeenCalled();
    expect(getAccessToken()).toBeNull();
    expect(await screen.findByText("Login Page Screen")).toBeInTheDocument();
  });

  it("shows friendly error messages and clears password inputs on API failure", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 400,
      message: "Current password is incorrect.",
      isNetworkError: false,
    };
    mockedAuthApi.changePassword.mockRejectedValueOnce(apiErr);

    renderSettingsApp();
    await screen.findByDisplayValue("Sam Support");

    const currentInput = screen.getByLabelText(/^current password$/i);
    const newInput = screen.getByLabelText(/^new password$/i);
    const confirmInput = screen.getByLabelText(/^confirm new password$/i);

    await user.type(currentInput, "WrongPass123!");
    await user.type(newInput, "NewPass1234!");
    await user.type(confirmInput, "NewPass1234!");
    await user.click(screen.getByRole("button", { name: /update password/i }));

    expect(
      await screen.findByText("Current password is incorrect."),
    ).toBeInTheDocument();
    expect(currentInput).toHaveValue("");
    expect(newInput).toHaveValue("");
    expect(confirmInput).toHaveValue("");
    expect(getAccessToken()).toBe("active-jwt-token");
  });
});
