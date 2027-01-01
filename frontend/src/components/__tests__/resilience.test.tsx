import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Suspense, lazy } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { setUnauthorizedHandler } from "@/api/client";
import { AuthContext, type AuthContextValue } from "@/auth/AuthContext";
import { ProtectedRoute } from "@/auth/ProtectedRoute";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";
import { RouteFallback } from "@/components/ui/RouteFallback";

function FlakyChild({ state }: { state: { shouldThrow: boolean } }) {
  if (state.shouldThrow) {
    throw new Error("SECRET_INTERNAL_STACK_TRACE_TOKEN");
  }
  return <div>Recovered Component Content</div>;
}

describe("Frontend resilience: ErrorBoundary, Lazy Loading, and Route Guards", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    setUnauthorizedHandler(null);
  });

  it("catches render errors, hides raw stack traces, emits safe diagnostics, and retries cleanly", async () => {
    const user = userEvent.setup();
    vi.spyOn(console, "error").mockImplementation(() => {});
    const onError = vi.fn();
    const childState = { shouldThrow: true };

    render(
      <ErrorBoundary
        name="tickets"
        onError={onError}
        onRetry={() => {
          childState.shouldThrow = false;
        }}
      >
        <FlakyChild state={childState} />
      </ErrorBoundary>,
    );

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByText("Something went wrong")).toBeInTheDocument();
    expect(
      screen.queryByText(/SECRET_INTERNAL_STACK_TRACE_TOKEN/i),
    ).not.toBeInTheDocument();

    expect(onError).toHaveBeenCalledTimes(1);
    expect(onError).toHaveBeenCalledWith({
      name: "Error",
      boundary: "tickets",
    });

    await user.click(screen.getByRole("button", { name: /try again/i }));
    expect(
      await screen.findByText("Recovered Component Content"),
    ).toBeInTheDocument();
  });

  it("renders lazy-loaded components with RouteFallback placeholder", async () => {
    const LazyView = lazy(
      () =>
        new Promise<{ default: React.ComponentType }>((resolve) => {
          window.setTimeout(() => {
            resolve({ default: () => <div>Lazy Feature Loaded</div> });
          }, 20);
        }),
    );

    render(
      <ErrorBoundary name="lazy-test">
        <Suspense fallback={<RouteFallback />}>
          <LazyView />
        </Suspense>
      </ErrorBoundary>,
    );

    expect(screen.getByRole("status", { name: /loading page/i })).toBeInTheDocument();
    expect(await screen.findByText("Lazy Feature Loaded")).toBeInTheDocument();
  });

  it("redirects unauthenticated visitors from ProtectedRoute without looping", async () => {
    const authValue: AuthContextValue = {
      user: null,
      token: null,
      isAuthenticated: false,
      isInitializing: false,
      login: vi.fn(),
      register: vi.fn(),
      logout: vi.fn(),
      clearSession: vi.fn(),
      refreshUser: vi.fn(),
    };

    render(
      <AuthContext.Provider value={authValue}>
        <MemoryRouter initialEntries={["/tickets"]}>
          <Routes>
            <Route path="/login" element={<div>Login Entry Screen</div>} />
            <Route
              path="/tickets"
              element={
                <ProtectedRoute>
                  <div>Protected Tickets</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>,
    );

    expect(await screen.findByText("Login Entry Screen")).toBeInTheDocument();
    expect(screen.queryByText("Protected Tickets")).not.toBeInTheDocument();
  });
});
