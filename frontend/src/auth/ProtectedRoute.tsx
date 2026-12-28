import { Navigate, useLocation } from "react-router-dom";
import type { ReactNode } from "react";

import { useAuth } from "@/hooks/useAuth";
import { BrandMark } from "@/components/ui/BrandMark";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { isAuthenticated, isInitializing } = useAuth();
  const location = useLocation();

  if (isInitializing) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4">
        <div className="flex flex-col items-center gap-4">
          <BrandMark size="lg" />
          <div className="flex items-center gap-2 text-sm text-ink-muted">
            <span className="h-2 w-2 animate-pulse rounded-full bg-accent" />
            Restoring your session…
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <>{children}</>;
}
