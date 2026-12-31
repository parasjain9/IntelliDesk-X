import type { ReactNode } from "react";

import { cn } from "@/utils/cn";

export type BadgeVariant =
  | "neutral"
  | "accent"
  | "success"
  | "warning"
  | "danger"
  | "info";

interface BadgeProps {
  children: ReactNode;
  variant?: BadgeVariant;
  dot?: boolean;
  className?: string;
}

const variantClasses: Record<BadgeVariant, string> = {
  neutral: "bg-surface-subtle text-ink-secondary ring-line",
  accent: "bg-accent-soft text-accent-strong ring-indigo-200/75",
  success: "bg-success-soft text-teal-800 ring-teal-200/75",
  warning: "bg-warning-soft text-amber-800 ring-amber-200/75",
  danger: "bg-danger-soft text-rose-800 ring-rose-200/75",
  info: "bg-info-soft text-sky-800 ring-sky-200/75",
};

const dotClasses: Record<BadgeVariant, string> = {
  neutral: "bg-slate-400",
  accent: "bg-accent",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  info: "bg-info",
};

export function Badge({
  children,
  variant = "neutral",
  dot = false,
  className,
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10.5px] font-medium tracking-[0.005em] ring-1 ring-inset whitespace-nowrap",
        variantClasses[variant],
        className,
      )}
    >
      {dot && (
        <span
          className={cn("h-1.5 w-1.5 rounded-full", dotClasses[variant])}
          aria-hidden="true"
        />
      )}
      {children}
    </span>
  );
}
