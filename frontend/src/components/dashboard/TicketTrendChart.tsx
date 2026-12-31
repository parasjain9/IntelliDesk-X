import { AlertCircle, TrendingUp } from "lucide-react";
import { useMemo, useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import type { LoadStatus } from "@/hooks/useOverviewData";
import type { TicketResponse } from "@/types/ticket";
import { computeTicketTrend } from "@/utils/dashboardMetrics";

const RANGES = [7, 14, 30] as const;
type RangeDays = (typeof RANGES)[number];

const SVG_WIDTH = 660;
const SVG_HEIGHT = 236;
const PAD_LEFT = 36;
const PAD_RIGHT = 16;
const PAD_TOP = 18;
const PAD_BOTTOM = 34;
const PLOT_W = SVG_WIDTH - PAD_LEFT - PAD_RIGHT;
const PLOT_H = SVG_HEIGHT - PAD_TOP - PAD_BOTTOM;

interface TicketTrendChartProps {
  status: LoadStatus;
  tickets: TicketResponse[];
  error: string | null;
  onRetry: () => void;
}

export function TicketTrendChart({
  status,
  tickets,
  error,
  onRetry,
}: TicketTrendChartProps) {
  const [rangeDays, setRangeDays] = useState<RangeDays>(14);
  const [activeIndex, setActiveIndex] = useState<number | null>(null);

  const points = useMemo(
    () => computeTicketTrend(tickets, rangeDays),
    [tickets, rangeDays],
  );

  const hasActivity = useMemo(
    () => points.some((p) => p.created > 0 || p.resolved > 0),
    [points],
  );

  const windowTotals = useMemo(
    () =>
      points.reduce(
        (acc, p) => ({
          created: acc.created + p.created,
          resolved: acc.resolved + p.resolved,
        }),
        { created: 0, resolved: 0 },
      ),
    [points],
  );

  const maxValue = useMemo(() => {
    const rawMax = points.reduce(
      (max, p) => Math.max(max, p.created, p.resolved),
      0,
    );
    if (rawMax <= 4) return 4;
    return Math.ceil(rawMax / 2) * 2;
  }, [points]);

  const xFor = (idx: number) => {
    if (points.length <= 1) return PAD_LEFT + PLOT_W / 2;
    return PAD_LEFT + (idx / (points.length - 1)) * PLOT_W;
  };
  const yFor = (val: number) => PAD_TOP + PLOT_H - (val / maxValue) * PLOT_H;

  const createdLinePath = useMemo(() => {
    if (points.length === 0) return "";
    return points
      .map((p, i) => `${i === 0 ? "M" : "L"}${xFor(i).toFixed(1)},${yFor(p.created).toFixed(1)}`)
      .join(" ");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [points, maxValue]);

  const createdAreaPath = useMemo(() => {
    if (points.length === 0) return "";
    const baseline = PAD_TOP + PLOT_H;
    const firstX = xFor(0).toFixed(1);
    const lastX = xFor(points.length - 1).toFixed(1);
    return `${createdLinePath} L${lastX},${baseline.toFixed(1)} L${firstX},${baseline.toFixed(1)} Z`;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [createdLinePath, points.length]);

  const resolvedLinePath = useMemo(() => {
    if (points.length === 0) return "";
    return points
      .map((p, i) => `${i === 0 ? "M" : "L"}${xFor(i).toFixed(1)},${yFor(p.resolved).toFixed(1)}`)
      .join(" ");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [points, maxValue]);

  const yTicks = useMemo(() => {
    const step = maxValue / 4;
    return [0, step, step * 2, step * 3, maxValue].map((v) => Math.round(v));
  }, [maxValue]);

  const xLabelStep = rangeDays === 30 ? 5 : rangeDays === 14 ? 2 : 1;
  const activePoint = activeIndex !== null ? points[activeIndex] ?? null : null;

  return (
    <Card className="flex flex-col xl:col-span-2">
      <CardHeader
        title="Ticket Volume Trend"
        description="Daily tickets created vs. resolved/closed from loaded backend records (UTC)"
        action={
          <div
            role="group"
            aria-label="Trend date range"
            className="inline-flex rounded-lg border border-line bg-canvas p-0.5"
          >
            {RANGES.map((days) => {
              const selected = rangeDays === days;
              return (
                <button
                  key={days}
                  type="button"
                  onClick={() => {
                    setRangeDays(days);
                    setActiveIndex(null);
                  }}
                  aria-pressed={selected}
                  className={`cursor-pointer rounded-[6px] px-2.5 py-1 text-[11px] font-semibold transition-all duration-150 ${
                    selected
                      ? "bg-surface text-ink shadow-[0_1px_2px_rgba(12,18,34,0.08)] ring-1 ring-line/80"
                      : "text-ink-muted hover:text-ink"
                  }`}
                >
                  {days}D
                </button>
              );
            })}
          </div>
        }
      />

      <CardContent className="flex flex-1 flex-col justify-between gap-4">
        {status === "loading" && (
          <div className="space-y-3 py-2">
            <Skeleton className="h-[205px] w-full rounded-xl" />
            <div className="flex justify-between">
              <Skeleton className="h-3 w-16" />
              <Skeleton className="h-3 w-16" />
              <Skeleton className="h-3 w-16" />
            </div>
          </div>
        )}

        {status === "error" && (
          <EmptyState
            icon={<AlertCircle className="h-4 w-4 text-danger" />}
            title="Unable to load ticket trend"
            description={error ?? "GET /api/v1/tickets did not respond."}
            action={
              <Button variant="secondary" size="sm" onClick={onRetry}>
                Retry
              </Button>
            }
          />
        )}

        {status === "ready" && !hasActivity && (
          <EmptyState
            icon={<TrendingUp className="h-4 w-4" />}
            title={`No ticket activity in the last ${rangeDays} days`}
            description="No tickets in the loaded batch have created or resolved timestamps inside this window."
          />
        )}

        {status === "ready" && hasActivity && (
          <>
            {/* Legend + live interactive readout bar */}
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-4 text-[11.5px]">
                <span className="inline-flex items-center gap-2 font-medium text-ink-secondary">
                  <svg viewBox="0 0 14 4" className="h-1 w-3.5" aria-hidden="true">
                    <line x1="0" y1="2" x2="14" y2="2" stroke="#4f46e5" strokeWidth="2.5" strokeLinecap="round" />
                  </svg>
                  Created
                  <span className="tabular-nums rounded bg-canvas px-1.5 py-0.5 text-[10.5px] font-semibold text-ink ring-1 ring-line">
                    {windowTotals.created}
                  </span>
                </span>
                <span className="inline-flex items-center gap-2 font-medium text-ink-secondary">
                  <svg viewBox="0 0 14 4" className="h-1 w-3.5" aria-hidden="true">
                    <line x1="0" y1="2" x2="14" y2="2" stroke="#0d9488" strokeWidth="2.5" strokeDasharray="3 2.5" strokeLinecap="round" />
                  </svg>
                  Resolved / Closed
                  <span className="tabular-nums rounded bg-canvas px-1.5 py-0.5 text-[10.5px] font-semibold text-ink ring-1 ring-line">
                    {windowTotals.resolved}
                  </span>
                </span>
              </div>

              <div className="min-h-[24px] text-[11px]">
                {activePoint ? (
                  <span className="tabular-nums inline-flex items-center gap-2 rounded-md bg-sidebar px-2.5 py-1 font-medium text-slate-200 shadow-xs">
                    <span className="text-slate-400">{activePoint.label}</span>
                    <span className="h-3 w-px bg-slate-700" aria-hidden="true" />
                    <span className="text-indigo-300">{activePoint.created} created</span>
                    <span className="text-teal-300">{activePoint.resolved} resolved</span>
                  </span>
                ) : (
                  <span className="text-ink-subtle">Hover or focus a day to inspect</span>
                )}
              </div>
            </div>

            <div className="w-full overflow-x-auto">
              <svg
                viewBox={`0 0 ${SVG_WIDTH} ${SVG_HEIGHT}`}
                className="h-[236px] w-full min-w-[360px]"
                role="img"
                aria-label={`Ticket trend over the last ${rangeDays} days`}
                onMouseLeave={() => setActiveIndex(null)}
              >
                <defs>
                  <linearGradient id="trendCreatedArea" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#4f46e5" stopOpacity="0.16" />
                    <stop offset="100%" stopColor="#4f46e5" stopOpacity="0.005" />
                  </linearGradient>
                </defs>

                {/* Horizontal gridlines + Y labels */}
                {yTicks.map((tick, i) => {
                  const y = yFor(tick);
                  return (
                    <g key={`${tick}-${i}`}>
                      <line
                        x1={PAD_LEFT}
                        x2={SVG_WIDTH - PAD_RIGHT}
                        y1={y}
                        y2={y}
                        stroke={tick === 0 ? "#cbd5e1" : "#eef0f4"}
                        strokeWidth="1"
                      />
                      <text
                        x={PAD_LEFT - 10}
                        y={y + 3.5}
                        textAnchor="end"
                        fontSize="10"
                        fill="#909cb2"
                      >
                        {tick}
                      </text>
                    </g>
                  );
                })}

                {/* Active vertical crosshair */}
                {activeIndex !== null && (
                  <line
                    x1={xFor(activeIndex)}
                    x2={xFor(activeIndex)}
                    y1={PAD_TOP}
                    y2={PAD_TOP + PLOT_H}
                    stroke="#cdd4e0"
                    strokeWidth="1"
                    strokeDasharray="3 3"
                  />
                )}

                {/* Created area & line */}
                <path d={createdAreaPath} fill="url(#trendCreatedArea)" />
                <path
                  d={createdLinePath}
                  fill="none"
                  stroke="#4f46e5"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />

                {/* Resolved dashed line */}
                <path
                  d={resolvedLinePath}
                  fill="none"
                  stroke="#0d9488"
                  strokeWidth="2"
                  strokeDasharray="4 4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />

                {/* X-axis labels */}
                {points.map((point, idx) => {
                  const showLabel =
                    idx === 0 ||
                    idx === points.length - 1 ||
                    idx % xLabelStep === 0;
                  if (!showLabel) return null;
                  return (
                    <text
                      key={point.dateKey}
                      x={xFor(idx)}
                      y={SVG_HEIGHT - 10}
                      textAnchor={
                        idx === 0
                          ? "start"
                          : idx === points.length - 1
                            ? "end"
                            : "middle"
                      }
                      fontSize="10"
                      fill="#909cb2"
                    >
                      {point.label}
                    </text>
                  );
                })}

                {/* Data markers & accessible focus/hover hit areas */}
                {points.map((point, idx) => {
                  const cx = xFor(idx);
                  const cyCreated = yFor(point.created);
                  const cyResolved = yFor(point.resolved);
                  const isActive = activeIndex === idx;
                  const sliceWidth =
                    points.length > 1 ? PLOT_W / (points.length - 1) : PLOT_W;

                  return (
                    <g key={`pt-${point.dateKey}`}>
                      {(isActive || point.created > 0) && (
                        <circle
                          cx={cx}
                          cy={cyCreated}
                          r={isActive ? 4.5 : 2.5}
                          fill="#ffffff"
                          stroke="#4f46e5"
                          strokeWidth="2"
                        />
                      )}
                      {(isActive || point.resolved > 0) && (
                        <circle
                          cx={cx}
                          cy={cyResolved}
                          r={isActive ? 4 : 2.25}
                          fill="#ffffff"
                          stroke="#0d9488"
                          strokeWidth="2"
                        />
                      )}
                      <rect
                        x={Math.max(PAD_LEFT, cx - sliceWidth / 2)}
                        y={PAD_TOP}
                        width={sliceWidth}
                        height={PLOT_H}
                        fill="transparent"
                        onMouseEnter={() => setActiveIndex(idx)}
                        onFocus={() => setActiveIndex(idx)}
                        onBlur={() => setActiveIndex(null)}
                        tabIndex={0}
                        aria-label={`${point.label}: ${point.created} created, ${point.resolved} resolved`}
                      />
                    </g>
                  );
                })}
              </svg>
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
