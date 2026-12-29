import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { AuthProvider } from "@/auth/AuthContext";
import { ProtectedRoute } from "@/auth/ProtectedRoute";
import { ToastViewport } from "@/components/ui/Toast";
import { ToastProvider } from "@/hooks/useToast";
import { AppLayout } from "@/layouts/AppLayout";
import { AuthLayout } from "@/layouts/AuthLayout";
import { ForgotPasswordPage } from "@/pages/ForgotPasswordPage";
import { LoginPage } from "@/pages/LoginPage";
import { OverviewPage } from "@/pages/OverviewPage";
import { RegisterPage } from "@/pages/RegisterPage";
import { ResetPasswordPage } from "@/pages/ResetPasswordPage";
import { SectionUnavailablePage } from "@/pages/SectionUnavailablePage";
import { VerifyEmailPage } from "@/pages/VerifyEmailPage";

export function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            {/* Public authentication routes */}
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
                  <VerifyEmailPage />
                </AuthLayout>
              }
            />
            <Route
              path="/forgot-password"
              element={
                <AuthLayout>
                  <ForgotPasswordPage />
                </AuthLayout>
              }
            />
            <Route
              path="/reset-password"
              element={
                <AuthLayout>
                  <ResetPasswordPage />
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
              <Route path="/" element={<OverviewPage />} />
              <Route
                path="/tickets"
                element={
                  <SectionUnavailablePage
                    title="Tickets Workspace"
                    description="The interactive ticket queue, creation drawer, filters, and detail view are scheduled for the next frontend phase."
                    backendEndpoints={[
                      "GET /api/v1/tickets",
                      "POST /api/v1/tickets",
                      "GET /api/v1/tickets/{ticket_id}",
                      "PATCH /api/v1/tickets/{ticket_id}",
                      "DELETE /api/v1/tickets/{ticket_id}",
                    ]}
                  />
                }
              />
              <Route
                path="/incidents"
                element={
                  <SectionUnavailablePage
                    title="Incidents & Discovery"
                    description="Clustered incident inspection, ticket linking, and administrator-triggered DBSCAN discovery controls are planned next."
                    backendEndpoints={[
                      "GET /api/v1/incidents",
                      "POST /api/v1/incidents",
                      "POST /api/v1/incidents/discover",
                      "GET /api/v1/incidents/{incident_id}",
                      "POST /api/v1/incidents/{incident_id}/tickets/{ticket_id}",
                    ]}
                  />
                }
              />
              <Route
                path="/intelligence"
                element={
                  <SectionUnavailablePage
                    title="Intelligence Studio"
                    description="The interactive workbench for unified ticket analysis, queue/priority/sentiment predictions, and similar-ticket lookup is coming soon."
                    backendEndpoints={[
                      "POST /api/v1/intelligence/analyze",
                      "POST /api/v1/predictions/queue",
                      "POST /api/v1/predictions/priority",
                      "POST /api/v1/predictions/sentiment",
                      "POST /api/v1/predictions/similar-tickets",
                    ]}
                  />
                }
              />
              <Route
                path="/knowledge-base"
                element={
                  <SectionUnavailablePage
                    title="Knowledge Base & RAG"
                    description="Semantic knowledge search and grounded RAG Q&A powered by pgvector and your OpenAI-compatible LLM provider will live here."
                    backendEndpoints={["POST /api/v1/rag/ask"]}
                  />
                }
              />
              <Route
                path="/settings"
                element={
                  <SectionUnavailablePage
                    title="Account & Settings"
                    description="Profile editing, user administration, and system preferences will be added in a subsequent release."
                    backendEndpoints={["GET /api/v1/auth/me", "GET /health"]}
                  />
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
