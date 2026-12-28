import { useState, type ReactNode } from "react";

import { cn } from "@/utils/cn";

interface TooltipProps {
  label: string;
  children: ReactNode;
  position?: "right" | "top" | "bottom";
  disabled?: boolean;
}

export function Tooltip({
  label,
  children,
  position = "right",
  disabled = false,
}: TooltipProps) {
  const [visible, setVisible] = useState(false);

  if (disabled) {
    return <>{children}</>;
  }

  return (
    <div
      className="relative inline-flex"
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
      onFocus={() => setVisible(true)}
      onBlur={() => setVisible(false)}
    >
      {children}
      {visible && (
        <span
          role="tooltip"
          className={cn(
            "pointer-events-none absolute z-50 rounded-md bg-ink px-2.5 py-1 text-[11px] font-medium whitespace-nowrap text-white shadow-md",
            position === "right" && "left-full top-1/2 ml-2.5 -translate-y-1/2",
            position === "top" && "bottom-full left-1/2 mb-2 -translate-x-1/2",
            position === "bottom" && "top-full left-1/2 mt-2 -translate-x-1/2",
          )}
        >
          {label}
        </span>
      )}
    </div>
  );
}
