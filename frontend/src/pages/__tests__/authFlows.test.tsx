import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { authApi } from "@/api/authApi";
import { AuthProvider } from "@/auth/AuthContext";
import { ProtectedRoute } from "@/auth/ProtectedRoute";
import { ToastViewport } from "@/components/ui/Toast";
import { ToastProvider } from "@/hooks/useToast";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { VerifyEmailPage } from "@/pages/VerifyEmailPage";
import type { ApiError } from "@/types/api";
import type { RegisterResponse, TokenResponse, UserResponse } from "@/types/auth";

vi.mock("@/api/authApi", () => ({
  authApi: {
    login: vi.fn(),
    register: vi.fn(),
    verifyEmail: vi.fn(),
    resendVerificationOtp: vi.fn(),
    forgotPassword: vi.fn(),
    resetPassword: vi.fn(),
    me: vi.fn(),
    logout: vi.fn(),
    changePassword: vi.fn(),
  },
}));

const mockedAuthApi = vi.mocked(authApi);

const baseUser: UserResponse = {
  id: 1,
  full_name: "Alice Customer",
  email: "alice@example.com",
  role: "customer",
  is_active: true,
  is_email_verified: true,
  email_verified_at: "2026-12-29T12:00:00Z",
  created_at: "2026-12-29T12:00:00Z",
  updated_at: "2026-12-29T12:00:00Z",
};

const tokenResponse: TokenResponse = {
  access_token: "test-jwt-token",
  token_type: "bearer",
  expires_in: 1800,
  user: baseUser,
};

function renderAuthRoutes(
  initialEntries: Array<string | { pathname: string; state?: unknown }>,
) {
  return render(
    <ToastProvider>
      <AuthProvider>
        <MemoryRouter initialEntries={initialEntries}>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/verify-email" element={<VerifyEmailPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <div>Dashboard Home</div>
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

describe("IntelliDesk X Web Authentication Flows", () => {
  it("routes to /verify-email without auto-login when verification is required", async () => {
    const user = userEvent.setup();
    const regResponse: RegisterResponse = {
      ...baseUser,
      is_email_verified: false,
      email_verified_at: null,
      requires_email_verification: true,
      message: "Account created. Please check your email for the 6-digit verification code.",
      resend_cooldown_seconds: 30,
    };
    mockedAuthApi.register.mockResolvedValueOnce(regResponse);

    renderAuthRoutes(["/register"]);

    await user.type(screen.getByLabelText("Full name"), "Alice Customer");
    await user.type(screen.getByLabelText("Email address"), "alice@example.com");
    await user.type(screen.getByLabelText("Password"), "StrongPassword123!");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(await screen.findByRole("heading", { name: /verify your email/i })).toBeInTheDocument();
    expect(screen.getByLabelText("Email address")).toHaveValue("alice@example.com");
    expect(mockedAuthApi.login).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: /resend code in 30s/i })).toBeDisabled();
  });

  it("auto-logs in and opens dashboard when verification is disabled", async () => {
    const user = userEvent.setup();
    const regResponse: RegisterResponse = {
      ...baseUser,
      requires_email_verification: false,
      message: "Account created successfully.",
      resend_cooldown_seconds: null,
    };
    mockedAuthApi.register.mockResolvedValueOnce(regResponse);
    mockedAuthApi.login.mockResolvedValueOnce(tokenResponse);

    renderAuthRoutes(["/register"]);

    await user.type(screen.getByLabelText("Full name"), "Alice Customer");
    await user.type(screen.getByLabelText("Email address"), "alice@example.com");
    await user.type(screen.getByLabelText("Password"), "StrongPassword123!");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    expect(await screen.findByText("Dashboard Home")).toBeInTheDocument();
    expect(mockedAuthApi.login).toHaveBeenCalledWith({
      email: "alice@example.com",
      password: "StrongPassword123!",
    });
  });

  it("verifies valid 6-digit OTP and navigates to /login", async () => {
    const user = userEvent.setup();
    mockedAuthApi.verifyEmail.mockResolvedValueOnce({
      message: "Email address verified successfully.",
      email: "alice@example.com",
      is_email_verified: true,
      email_verified_at: "2026-12-29T12:05:00Z",
    });

    renderAuthRoutes([
      { pathname: "/verify-email", state: { email: "alice@example.com", cooldownSeconds: 0 } },
    ]);

    await user.type(screen.getByLabelText("6-digit verification code"), "48ab2910");
    expect(screen.getByLabelText("6-digit verification code")).toHaveValue("482910");
    await user.click(screen.getByRole("button", { name: /verify email/i }));

    expect(await screen.findByRole("heading", { name: /sign in to intellidesk x/i })).toBeInTheDocument();
    expect(mockedAuthApi.verifyEmail).toHaveBeenCalledWith({
      email: "alice@example.com",
      otp_code: "482910",
    });
    expect(screen.getByText(/has been verified/i)).toBeInTheDocument();
  });

  it("shows validation and API errors for invalid OTP", async () => {
    const user = userEvent.setup();
    const apiErr: ApiError = {
      status: 400,
      message: "Invalid verification code. 4 attempt(s) remaining.",
      isNetworkError: false,
    };
    mockedAuthApi.verifyEmail.mockRejectedValueOnce(apiErr);

    renderAuthRoutes([
      { pathname: "/verify-email", state: { email: "alice@example.com" } },
    ]);

    await user.type(screen.getByLabelText("6-digit verification code"), "123");
    await user.click(screen.getByRole("button", { name: /verify email/i }));
    expect(screen.getByText(/enter the 6-digit verification code/i)).toBeInTheDocument();
    expect(mockedAuthApi.verifyEmail).not.toHaveBeenCalled();

    await user.clear(screen.getByLabelText("6-digit verification code"));
    await user.type(screen.getByLabelText("6-digit verification code"), "123456");
    await user.click(screen.getByRole("button", { name: /verify email/i }));

    expect(await screen.findByText(/4 attempt\(s\) remaining/i)).toBeInTheDocument();
  });

  it("enforces 30-second countdown when resending OTP", async () => {
    vi.useFakeTimers();
    try {
      mockedAuthApi.resendVerificationOtp.mockResolvedValueOnce({
        message: "If the account requires verification, a new 6-digit code has been sent.",
        resend_cooldown_seconds: 30,
      });

      renderAuthRoutes([
        { pathname: "/verify-email", state: { email: "alice@example.com", cooldownSeconds: 0 } },
      ]);

      const resendBtn = screen.getByRole("button", { name: /resend verification code/i });
      expect(resendBtn).toBeEnabled();

      await act(async () => {
        fireEvent.click(resendBtn);
      });

      expect(mockedAuthApi.resendVerificationOtp).toHaveBeenCalledWith({
        email: "alice@example.com",
      });
      expect(screen.getByRole("button", { name: /resend code in 30s/i })).toBeDisabled();

      act(() => {
        vi.advanceTimersByTime(5000);
      });
      expect(screen.getByRole("button", { name: /resend code in 25s/i })).toBeDisabled();

      act(() => {
        vi.advanceTimersByTime(25000);
      });
      expect(screen.getByRole("button", { name: /resend verification code/i })).toBeEnabled();
    } finally {
      vi.useRealTimers();
    }
  });

  it("shows verification banner and navigates to /verify-email on unverified login (403)", async () => {
    const user = userEvent.setup();
    const unverifiedError: ApiError = {
      status: 403,
      code: "email_not_verified",
      message: "Email address is not verified. Please verify your email with the 6-digit code sent to your inbox.",
      isNetworkError: false,
    };
    mockedAuthApi.login.mockRejectedValueOnce(unverifiedError);

    renderAuthRoutes(["/login"]);

    await user.type(screen.getByLabelText("Email address"), "alice@example.com");
    await user.type(screen.getByLabelText("Password"), "StrongPassword123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText(/email address is not verified/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /verify your email/i }));

    expect(await screen.findByRole("heading", { name: /verify your email/i })).toBeInTheDocument();
    expect(screen.getByLabelText("Email address")).toHaveValue("alice@example.com");
  });

  it("submits forgot password and displays generic success message", async () => {
    const user = userEvent.setup();
    mockedAuthApi.forgotPassword.mockResolvedValueOnce({
      message: "If an account exists for that email address, a password reset link has been sent.",
    });

    renderAuthRoutes(["/forgot-password"]);

    await user.type(screen.getByLabelText("Email address"), "unknown@example.com");
    await user.click(screen.getByRole("button", { name: /send reset link/i }));

    expect(
      await screen.findByText(
        /if an account exists for that email address, a password reset link has been sent\./i,
      ),
    ).toBeInTheDocument();
    expect(mockedAuthApi.forgotPassword).toHaveBeenCalledWith({
      email: "unknown@example.com",
    });
  });

  it("resets password from URL query token and redirects to /login", async () => {
    const user = userEvent.setup();
    mockedAuthApi.resetPassword.mockResolvedValueOnce({
      message: "Password has been reset successfully. You can now sign in with your new password.",
    });

    renderAuthRoutes(["/reset-password?token=valid-reset-token-123456"]);

    await user.type(screen.getByLabelText("New password"), "NewStrongPass456!");
    await user.type(screen.getByLabelText("Confirm new password"), "NewStrongPass456!");
    await user.click(screen.getByRole("button", { name: /reset password/i }));

    expect(await screen.findByRole("heading", { name: /sign in to intellidesk x/i })).toBeInTheDocument();
    expect(mockedAuthApi.resetPassword).toHaveBeenCalledWith({
      token: "valid-reset-token-123456",
      new_password: "NewStrongPass456!",
    });
  });

  it("handles missing and invalid/expired reset tokens cleanly", async () => {
    const user = userEvent.setup();
    const invalidErr: ApiError = {
      status: 400,
      message: "Invalid or expired password reset token.",
      isNetworkError: false,
    };
    mockedAuthApi.resetPassword.mockRejectedValueOnce(invalidErr);

    const { unmount } = renderAuthRoutes(["/reset-password"]);
    expect(screen.getByText(/missing a valid token/i)).toBeInTheDocument();
    unmount();

    renderAuthRoutes(["/reset-password?token=expired-reset-token-1234"]);
    await user.type(screen.getByLabelText("New password"), "NewStrongPass456!");
    await user.type(screen.getByLabelText("Confirm new password"), "NewStrongPass456!");
    await user.click(screen.getByRole("button", { name: /reset password/i }));

    await waitFor(() => {
      expect(screen.getByText(/invalid or expired password reset token/i)).toBeInTheDocument();
    });
  });

  it("preserves normal login flow into protected dashboard", async () => {
    const user = userEvent.setup();
    mockedAuthApi.login.mockResolvedValueOnce(tokenResponse);

    renderAuthRoutes(["/login"]);

    await user.type(screen.getByLabelText("Email address"), "alice@example.com");
    await user.type(screen.getByLabelText("Password"), "StrongPassword123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText("Dashboard Home")).toBeInTheDocument();
  });
});
