import { cn } from "@/utils/cn";

interface BrandMarkProps {
  size?: "sm" | "md" | "lg";
  inverted?: boolean;
  showWordmark?: boolean;
  className?: string;
}

const iconSizes = {
  sm: "h-7 w-7 rounded-lg",
  md: "h-8 w-8 rounded-lg",
  lg: "h-11 w-11 rounded-xl",
};

const svgSizes = {
  sm: "h-4 w-4",
  md: "h-4.5 w-4.5",
  lg: "h-6 w-6",
};

export function BrandMark({
  size = "md",
  inverted = false,
  showWordmark = false,
  className,
}: BrandMarkProps) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <div
        className={cn(
          "relative flex shrink-0 items-center justify-center bg-gradient-to-br from-indigo-500 via-indigo-600 to-cyan-500 shadow-sm ring-1 ring-white/20",
          iconSizes[size],
        )}
        aria-hidden="true"
      >
        <svg
          viewBox="0 0 24 24"
          fill="none"
          className={cn("text-white", svgSizes[size])}
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M6.5 6.5V17.5"
            stroke="currentColor"
            strokeWidth="2.4"
            strokeLinecap="round"
          />
          <path
            d="M11.5 6.5L18 17.5"
            stroke="currentColor"
            strokeWidth="2.4"
            strokeLinecap="round"
          />
          <path
            d="M18 6.5L11.5 17.5"
            stroke="currentColor"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeOpacity="0.88"
          />
          <circle cx="6.5" cy="12" r="1.6" fill="#67E8F9" />
        </svg>
      </div>
      {showWordmark && (
        <div className="flex flex-col leading-none">
          <span
            className={cn(
              "text-sm font-semibold tracking-tight",
              inverted ? "text-white" : "text-ink",
            )}
          >
            IntelliDesk <span className="text-indigo-400">X</span>
          </span>
          <span
            className={cn(
              "mt-0.5 text-[10px] font-medium tracking-wider uppercase",
              inverted ? "text-slate-400" : "text-ink-muted",
            )}
          >
            Support AI
          </span>
        </div>
      )}
    </div>
  );
}
