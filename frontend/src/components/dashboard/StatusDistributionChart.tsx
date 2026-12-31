import { AlertCircle, PieChart } from "lucide-react";
import { useMemo, useState } from "react";

import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import type { LoadStatus } from "@/hooks/useOverviewData";
import type { TicketResponse } from "@/types/ticket";
import { computeStatusDistribution } from "@/utils/dashboardMetrics";

const RADIUS = 54;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

interface StatusDistributionChartProps {
  status: LoadStatus;
  tickets: TicketResponse[];
  error: string | null;
}

export function StatusDistributionChart({
  status,
  tickets,
  error,
}: StatusDistributionChartProps) {
  const [hoveredStatus, setHoveredStatus] = useState<string | null>(null);

  const items = useMemo(() => computeStatusDistribution(tickets), [tickets]);
  const total = tickets.length;

  const segments = useMemo(() => {
    let accumulated = 0;
    return items
      .filter((item) => item.count > 0)
      .map((item) => {
        const fraction = total > 0 ? item.count / total : 0;
        const length = fraction * CIRCUMFERENCE;
        const dashOffset = -accumulated;
        accumulated += length;
        return {
          ...item,
          dashArray: `${length.toFixed(2)} ${CIRCUMFERENCE.toFixed(2)}`,
          dashOffset: dashOffset.toFixed(2),
        };
      });
  }, [items, total]);

  const activeItem = items.find((item) => item.status === hoveredStatus) ?? null;

  return (
    <Card className="flex flex-col">
      <CardHeader
        title="Status Distribution"
        description="Proportion across loaded support tickets"
      />
      <CardContent className="flex flex-1 flex-col justify-between gap-5">
        {status === "loading" && (
          <div className="flex flex-col items-center gap-5 py-3">
            <Skeleton className="h-36 w-36 rounded-full" />
            <div className="w-full space-y-2">
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-full" />
            </div>
          </div>
        )}

        {status === "error" && (
          <EmptyState
            icon={<AlertCircle className="h-4 w-4 text-danger" />}
            title="Distribution unavailable"
            description={error ?? "Could not load ticket statuses."}
          />
        )}

        {status === "ready" && total === 0 && (
          <EmptyState
            icon={<PieChart className="h-4 w-4" />}
            title="No tickets to visualize"
            description="Status proportions appear once tickets exist in GET /api/v1/tickets."
          />
        )}

        {status === "ready" && total > 0 && (
          <>
            <div className="relative mx-auto flex h-40 w-40 items-center justify-center pt-1">
              <svg
                viewBox="0 0 140 140"
                className="h-36 w-36 -rotate-90"
                role="img"
                aria-label="Ticket status distribution chart"
              >
                <circle
                  cx="70"
                  cy="70"
                  r={RADIUS}
                  fill="none"
                  stroke="#f1f3f7"
                  strokeWidth="14"
                />
                {segments.map((segment) => {
                  const isHighlighted = hoveredStatus === segment.status;
                  return (
                    <circle
                      key={segment.status}
                      cx="70"
                      cy="70"
                      r={RADIUS}
                      fill="none"
                      stroke={segment.color}
                      strokeWidth={isHighlighted ? "17" : "14"}
                      strokeDasharray={segment.dashArray}
                      strokeDashoffset={segment.dashOffset}
                      className="cursor-pointer transition-all duration-150"
                      onMouseEnter={() => setHoveredStatus(segment.status)}
                      onMouseLeave={() => setHoveredStatus(null)}
                    >
                      <title>
                        {segment.label}: {segment.count} ({segment.percentage}%)
                      </title>
                    </circle>
                  );
                })}
              </svg>
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
                <span className="tabular-nums text-[26px] font-semibold leading-none tracking-[-0.03em] text-ink">
                  {activeItem ? activeItem.count : total}
                </span>
                <span className="mt-1 text-[10.5px] font-medium text-ink-muted">
                  {activeItem ? activeItem.label : "Total"}
                </span>
              </div>
            </div>

            <ul className="divide-y divide-line/60 border-t border-line/70 pt-1">
              {items.map((item) => {
                const isActive = hoveredStatus === item.status;
                return (
                  <li
                    key={item.status}
                    onMouseEnter={() => setHoveredStatus(item.status)}
                    onMouseLeave={() => setHoveredStatus(null)}
                    className={`flex items-center justify-between px-2 py-2 text-xs transition-colors ${
                      isActive ? "rounded-md bg-surface-subtle" : "hover:bg-canvas/70"
                    }`}
                  >
                    <div className="flex items-center gap-2.5">
                      <svg viewBox="0 0 10 10" className="h-2.5 w-2.5 shrink-0" aria-hidden="true">
                        <circle cx="5" cy="5" r="5" fill={item.color} />
                      </svg>
                      <span className="font-medium text-ink">{item.label}</span>
                    </div>
                    <div className="tabular-nums flex items-center gap-2.5">
                      <span className="font-semibold text-ink">{item.count}</span>
                      <span className="w-10 text-right text-[11px] text-ink-muted">
                        {item.percentage.toFixed(0)}%
                      </span>
                    </div>
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </CardContent>
    </Card>
  );
}
