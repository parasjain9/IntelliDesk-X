import { AlertTriangle, RotateCcw } from "lucide-react";
import { Component, type ErrorInfo, type ReactNode } from "react";

import { Button } from "@/components/ui/Button";

export interface SafeErrorDiagnostic {
  name: string;
  boundary?: string;
}

interface ErrorBoundaryProps {
  children: ReactNode;
  name?: string;
  title?: string;
  description?: string;
  onRetry?: () => void;
  onError?: (diagnostic: SafeErrorDiagnostic) => void;
  fullPage?: boolean;
}

interface ErrorBoundaryState {
  hasError: boolean;
}

/**
 * Reusable React Error Boundary that shields users from blank screens and
 * raw stack traces while emitting only safe non-sensitive diagnostics.
 */
export class ErrorBoundary extends Component<
  ErrorBoundaryProps,
  ErrorBoundaryState
> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: Error, _errorInfo: ErrorInfo): void {
    // Emit only safe error metadata (never stack traces, component trees, tokens, or user data).
    const diagnostic: SafeErrorDiagnostic = {
      name: error?.name || "RenderError",
      boundary: this.props.name,
    };
    this.props.onError?.(diagnostic);
  }

  handleRetry = (): void => {
    this.props.onRetry?.();
    this.setState({ hasError: false });
  };

  handleReload = (): void => {
    window.location.reload();
  };

  render(): ReactNode {
    if (!this.state.hasError) {
      return this.props.children;
    }

    const {
      title = "Something went wrong",
      description = "An unexpected display error occurred. You can retry rendering this view or reload the page.",
      fullPage = false,
    } = this.props;

    return (
      <div
        role="alert"
        className={
          fullPage
            ? "flex min-h-screen items-center justify-center bg-canvas px-4 py-12"
            : "flex min-h-[320px] items-center justify-center px-4 py-10"
        }
      >
        <div className="w-full max-w-md rounded-xl border border-line bg-surface p-6 text-center shadow-[var(--shadow-card)]">
          <div className="mx-auto mb-3.5 flex h-11 w-11 items-center justify-center rounded-xl bg-danger-soft text-danger ring-1 ring-inset ring-rose-200/80">
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-base font-semibold tracking-[-0.015em] text-ink">
            {title}
          </h2>
          <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">
            {description}
          </p>
          <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
            <Button
              size="sm"
              onClick={this.handleRetry}
              leftIcon={<RotateCcw className="h-3.5 w-3.5" />}
            >
              Try Again
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={this.handleReload}
            >
              Reload Page
            </Button>
          </div>
        </div>
      </div>
    );
  }
}
