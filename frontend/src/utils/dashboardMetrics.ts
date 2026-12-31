import type { IncidentResponse } from "@/types/incident";
import type { TicketResponse, TicketStatus } from "@/types/ticket";

export interface TicketSummary {
  total: number;
  open: number;
  inProgress: number;
  resolved: number;
  closed: number;
  resolvedOrClosed: number;
  resolutionRate: number | null;
}

export interface IncidentSummary {
  total: number;
  open: number;
  investigating: number;
  resolved: number;
  closed: number;
  active: number;
  highOrCriticalActive: number;
}

export interface StatusDistributionItem {
  status: TicketStatus;
  label: string;
  count: number;
  percentage: number;
  color: string;
  softClass: string;
}

export interface BreakdownItem {
  key: string;
  label: string;
  count: number;
  percentage: number;
  color: string;
}

export interface TicketTrendPoint {
  dateKey: string;
  label: string;
  created: number;
  resolved: number;
}

const STATUS_META: Record<
  TicketStatus,
  { label: string; color: string; softClass: string }
> = {
  open: {
    label: "Open",
    color: "#d97706",
    softClass: "bg-warning-soft text-warning",
  },
  in_progress: {
    label: "In Progress",
    color: "#0284c7",
    softClass: "bg-info-soft text-info",
  },
  resolved: {
    label: "Resolved",
    color: "#0d9488",
    softClass: "bg-success-soft text-success",
  },
  closed: {
    label: "Closed",
    color: "#64748b",
    softClass: "bg-surface-subtle text-ink-secondary",
  },
};

const STATUS_ORDER: TicketStatus[] = [
  "open",
  "in_progress",
  "resolved",
  "closed",
];

function toUtcDayKey(date: Date): string {
  const year = date.getUTCFullYear();
  const month = String(date.getUTCMonth() + 1).padStart(2, "0");
  const day = String(date.getUTCDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function formatDayLabel(date: Date): string {
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

export function computeTicketSummary(tickets: TicketResponse[]): TicketSummary {
  let open = 0;
  let inProgress = 0;
  let resolved = 0;
  let closed = 0;

  for (const ticket of tickets) {
    switch (ticket.status) {
      case "open":
        open += 1;
        break;
      case "in_progress":
        inProgress += 1;
        break;
      case "resolved":
        resolved += 1;
        break;
      case "closed":
        closed += 1;
        break;
    }
  }

  const total = tickets.length;
  const resolvedOrClosed = resolved + closed;
  const resolutionRate =
    total > 0 ? Math.round((resolvedOrClosed / total) * 1000) / 10 : null;

  return {
    total,
    open,
    inProgress,
    resolved,
    closed,
    resolvedOrClosed,
    resolutionRate,
  };
}

export function computeIncidentSummary(
  incidents: IncidentResponse[],
): IncidentSummary {
  let open = 0;
  let investigating = 0;
  let resolved = 0;
  let closed = 0;
  let highOrCriticalActive = 0;

  for (const incident of incidents) {
    const isActive =
      incident.status === "open" || incident.status === "investigating";
    if (
      isActive &&
      (incident.severity === "high" || incident.severity === "critical")
    ) {
      highOrCriticalActive += 1;
    }

    switch (incident.status) {
      case "open":
        open += 1;
        break;
      case "investigating":
        investigating += 1;
        break;
      case "resolved":
        resolved += 1;
        break;
      case "closed":
        closed += 1;
        break;
    }
  }

  return {
    total: incidents.length,
    open,
    investigating,
    resolved,
    closed,
    active: open + investigating,
    highOrCriticalActive,
  };
}

export function computeStatusDistribution(
  tickets: TicketResponse[],
): StatusDistributionItem[] {
  const summary = computeTicketSummary(tickets);
  const counts: Record<TicketStatus, number> = {
    open: summary.open,
    in_progress: summary.inProgress,
    resolved: summary.resolved,
    closed: summary.closed,
  };

  return STATUS_ORDER.map((status) => {
    const count = counts[status];
    const percentage =
      summary.total > 0 ? Math.round((count / summary.total) * 1000) / 10 : 0;
    return {
      status,
      label: STATUS_META[status].label,
      count,
      percentage,
      color: STATUS_META[status].color,
      softClass: STATUS_META[status].softClass,
    };
  });
}

export function computePriorityBreakdown(
  tickets: TicketResponse[],
): BreakdownItem[] {
  const buckets: Record<string, number> = {
    urgent: 0,
    high: 0,
    medium: 0,
    low: 0,
    unassigned: 0,
  };

  for (const ticket of tickets) {
    const key = ticket.priority ?? "unassigned";
    buckets[key] = (buckets[key] ?? 0) + 1;
  }

  const total = tickets.length;
  const specs: Array<{ key: string; label: string; color: string }> = [
    { key: "urgent", label: "Urgent", color: "#e11d48" },
    { key: "high", label: "High", color: "#f97316" },
    { key: "medium", label: "Medium", color: "#d97706" },
    { key: "low", label: "Low", color: "#0d9488" },
    { key: "unassigned", label: "Unset", color: "#94a3b8" },
  ];

  return specs
    .map((spec) => {
      const count = buckets[spec.key] ?? 0;
      const percentage = total > 0 ? Math.round((count / total) * 1000) / 10 : 0;
      return { ...spec, count, percentage };
    })
    .filter((item) => item.count > 0 || item.key !== "unassigned");
}

export function computeQueueBreakdown(
  tickets: TicketResponse[],
  limit = 5,
): BreakdownItem[] {
  const counts = new Map<string, number>();
  for (const ticket of tickets) {
    const queue = ticket.queue?.trim() || "Unassigned";
    counts.set(queue, (counts.get(queue) ?? 0) + 1);
  }

  const palette = ["#4f46e5", "#0284c7", "#0d9488", "#d97706", "#64748b"];
  const total = tickets.length;

  return Array.from(counts.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, limit)
    .map(([label, count], idx) => ({
      key: label,
      label,
      count,
      percentage: total > 0 ? Math.round((count / total) * 1000) / 10 : 0,
      color: palette[idx % palette.length],
    }));
}

export function computeTicketTrend(
  tickets: TicketResponse[],
  days = 14,
  now: Date = new Date(),
): TicketTrendPoint[] {
  const safeDays = Math.max(1, Math.floor(days));
  const points: TicketTrendPoint[] = [];
  const indexByKey = new Map<string, number>();

  const endUtc = new Date(
    Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()),
  );

  for (let offset = safeDays - 1; offset >= 0; offset -= 1) {
    const day = new Date(endUtc.getTime() - offset * 86_400_000);
    const key = toUtcDayKey(day);
    indexByKey.set(key, points.length);
    points.push({
      dateKey: key,
      label: formatDayLabel(day),
      created: 0,
      resolved: 0,
    });
  }

  for (const ticket of tickets) {
    const createdDate = new Date(ticket.created_at);
    if (!Number.isNaN(createdDate.getTime())) {
      const idx = indexByKey.get(toUtcDayKey(createdDate));
      if (idx !== undefined) {
        points[idx].created += 1;
      }
    }

    if (ticket.status === "resolved" || ticket.status === "closed") {
      const resolvedDate = new Date(ticket.updated_at);
      if (!Number.isNaN(resolvedDate.getTime())) {
        const idx = indexByKey.get(toUtcDayKey(resolvedDate));
        if (idx !== undefined) {
          points[idx].resolved += 1;
        }
      }
    }
  }

  return points;
}
