import { AlertCircle, CheckCircle2, Info, TriangleAlert, X } from "lucide-react";

import { useToast, type ToastVariant } from "@/hooks/useToast";
import { cn } from "@/utils/cn";

const iconMap: Record<ToastVariant, typeof CheckCircle2> = {
  success: CheckCircle2,
  error: AlertCircle,
  info: Info,
  warning: TriangleAlert,
};

const styleMap: Record<ToastVariant, string> = {
  success: "border-teal-200 bg-surface text-ink",
  error: "border-rose-200 bg-surface text-ink",
  info: "border-sky-200 bg-surface text-ink",
  warning: "border-amber-200 bg-surface text-ink",
};

const iconColorMap: Record<ToastVariant, string> = {
  success: "text-success",
  error: "text-danger",
  info: "text-info",
  warning: "text-warning",
};

export function ToastViewport() {
  const { toasts, dismissToast } = useToast();

  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-full max-w-sm flex-col gap-2"
    >
      {toasts.map((toast) => {
        const Icon = iconMap[toast.variant];
        return (
          <div
            key={toast.id}
            role="status"
            className={cn(
              "animate-fade-in-up pointer-events-auto flex items-start gap-3 rounded-xl border p-3.5 shadow-[var(--shadow-elevated)]",
              styleMap[toast.variant],
            )}
          >
            <Icon
              className={cn("mt-0.5 h-4 w-4 shrink-0", iconColorMap[toast.variant])}
              aria-hidden="true"
            />
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-ink">{toast.title}</p>
              {toast.description && (
                <p className="mt-0.5 text-xs text-ink-muted">{toast.description}</p>
              )}
            </div>
            <button
              type="button"
              onClick={() => dismissToast(toast.id)}
              aria-label="Dismiss notification"
              className="cursor-pointer rounded-md p-0.5 text-ink-subtle transition-colors hover:bg-surface-subtle hover:text-ink"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
