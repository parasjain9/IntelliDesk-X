import type { ReactNode } from "react";

import { cn } from "@/utils/cn";

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-xl border border-dashed border-line-strong/75 bg-canvas/60 px-5 py-7 text-center",
        className,
      )}
    >
      <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-surface text-ink-muted shadow-xs ring-1 ring-line">
        {icon}
      </div>
      <h3 className="mt-3 text-[13px] font-semibold tracking-[-0.01em] text-ink">
        {title}
      </h3>
      <p className="mt-1 max-w-xs text-[11.5px] leading-relaxed text-ink-muted">
        {description}
      </p>
      {action && <div className="mt-3.5">{action}</div>}
    </div>
  );
}
