import { Suspense, lazy, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider } from "@/auth/AuthContext";
import { ProtectedRoute } from "@/auth/ProtectedRoute";
import { ErrorBoundary } from "@/components/ui/ErrorBoundary";
import { RouteFallback } from "@/components/ui/RouteFallback";
import { ToastViewport } from "@/components/ui/Toast";
import { ToastProvider } from "@/hooks/useToast";
import { AppLayout } from "@/layouts/AppLayout";
import { AuthLayout } from "@/layouts/AuthLayout";
import { LoginPage } from "@/pages/LoginPage";
import { RegisterPage } from "@/pages/RegisterPage";

// Lazy-load secondary auth flows and all major authenticated feature modules.
const VerifyEmailPage = lazy(() =>
  import("@/pages/VerifyEmailPage").then((m) => ({ default: m.VerifyEmailPage })),
);
const ForgotPasswordPage = lazy(() =>
  import("@/pages/ForgotPasswordPage").then((m) => ({
    default: m.ForgotPasswordPage,
  })),
);
const ResetPasswordPage = lazy(() =>
  import("@/pages/ResetPasswordPage").then((m) => ({
    default: m.ResetPasswordPage,
  })),
);
const OverviewPage = lazy(() =>
  import("@/pages/OverviewPage").then((m) => ({ default: m.OverviewPage })),
);
const TicketsPage = lazy(() =>
  import("@/pages/TicketsPage").then((m) => ({ default: m.TicketsPage })),
);
const IncidentsPage = lazy(() =>
  import("@/pages/IncidentsPage").then((m) => ({ default: m.IncidentsPage })),
);
const IntelligenceStudioPage = lazy(() =>
  import("@/pages/IntelligenceStudioPage").then((m) => ({
    default: m.IntelligenceStudioPage,
  })),
);
const KnowledgeBasePage = lazy(() =>
  import("@/pages/KnowledgeBasePage").then((m) => ({
    default: m.KnowledgeBasePage,
  })),
);
const ActivityCenterPage = lazy(() =>
  import("@/pages/ActivityCenterPage").then((m) => ({
    default: m.ActivityCenterPage,
  })),
);
const UsersPage = lazy(() =>
  import("@/pages/UsersPage").then((m) => ({ default: m.UsersPage })),
);
const SettingsPage = lazy(() =>
  import("@/pages/SettingsPage").then((m) => ({ default: m.SettingsPage })),
);

function LazyRoute({ name, children }: { name: string; children: ReactNode }) {
  return (
    <ErrorBoundary name={name}>
      <Suspense fallback={<RouteFallback />}>{children}</Suspense>
    </ErrorBoundary>
  );
}

export function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            {/* Public authentication routes (login/register eager for fast entry) */}
            <Route
              path="/login"
              element={
                <AuthLayout>
                  <LoginPage />
                </AuthLayout>
              }
            />
            <Route
              path="/register"
              element={
                <AuthLayout>
                  <RegisterPage />
                </AuthLayout>
              }
            />
            <Route
              path="/verify-email"
              element={
                <AuthLayout>
                  <LazyRoute name="verify-email">
                    <VerifyEmailPage />
                  </LazyRoute>
                </AuthLayout>
              }
            />
            <Route
              path="/forgot-password"
              element={
                <AuthLayout>
                  <LazyRoute name="forgot-password">
                    <ForgotPasswordPage />
                  </LazyRoute>
                </AuthLayout>
              }
            />
            <Route
              path="/reset-password"
              element={
                <AuthLayout>
                  <LazyRoute name="reset-password">
                    <ResetPasswordPage />
                  </LazyRoute>
                </AuthLayout>
              }
            />

            {/* Protected authenticated application shell */}
            <Route
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route
                path="/"
                element={
                  <LazyRoute name="overview">
                    <OverviewPage />
                  </LazyRoute>
                }
              />
              <Route
                path="/tickets"
                element={
                  <LazyRoute name="tickets">
                    <TicketsPage />
                  </LazyRoute>
                }
              />
              <Route
                path="/incidents"
                element={
                  <LazyRoute name="incidents">
                    <IncidentsPage />
                  </LazyRoute>
                }
              />
              <Route
                path="/intelligence"
                element={
                  <LazyRoute name="intelligence">
                    <IntelligenceStudioPage />
                  </LazyRoute>
                }
              />
              <Route
                path="/knowledge-base"
                element={
                  <LazyRoute name="knowledge-base">
                    <KnowledgeBasePage />
                  </LazyRoute>
                }
              />
              <Route
                path="/activity"
                element={
                  <LazyRoute name="activity">
                    <ActivityCenterPage />
                  </LazyRoute>
                }
              />
              <Route
                path="/users"
                element={
                  <LazyRoute name="users">
                    <UsersPage />
                  </LazyRoute>
                }
              />
              <Route
                path="/settings"
                element={
                  <LazyRoute name="settings">
                    <SettingsPage />
                  </LazyRoute>
                }
              />
            </Route>

            {/* Fallback */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
        <ToastViewport />
      </AuthProvider>
    </ToastProvider>
  );
}

export default App;
