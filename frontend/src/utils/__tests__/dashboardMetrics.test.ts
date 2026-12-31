import { describe, expect, it } from "vitest";

import type { IncidentResponse } from "@/types/incident";
import type { TicketResponse } from "@/types/ticket";
import {
  computeIncidentSummary,
  computePriorityBreakdown,
  computeQueueBreakdown,
  computeStatusDistribution,
  computeTicketSummary,
  computeTicketTrend,
} from "@/utils/dashboardMetrics";

function makeTicket(overrides: Partial<TicketResponse> = {}): TicketResponse {
  return {
    id: 1,
    subject: "Invoice question",
    description: "Details",
    status: "open",
    priority: "medium",
    queue: "Billing",
    language: "en",
    sentiment: null,
    resolution: null,
    created_by_id: 1,
    assigned_to_id: null,
    incident_id: null,
    created_at: "2026-12-30T10:00:00Z",
    updated_at: "2026-12-30T10:00:00Z",
    ...overrides,
  };
}

function makeIncident(
  overrides: Partial<IncidentResponse> = {},
): IncidentResponse {
  return {
    id: 1,
    title: "Payment webhook spike",
    description: null,
    status: "open",
    severity: "high",
    cluster_label: 0,
    first_seen_at: "2026-12-30T08:00:00Z",
    last_seen_at: "2026-12-30T10:00:00Z",
    created_at: "2026-12-30T08:00:00Z",
    updated_at: "2026-12-30T10:00:00Z",
    ...overrides,
  };
}

describe("dashboardMetrics", () => {
  it("computes ticket summary safely for empty and populated lists", () => {
    expect(computeTicketSummary([])).toEqual({
      total: 0,
      open: 0,
      inProgress: 0,
      resolved: 0,
      closed: 0,
      resolvedOrClosed: 0,
      resolutionRate: null,
    });

    const summary = computeTicketSummary([
      makeTicket({ id: 1, status: "open" }),
      makeTicket({ id: 2, status: "in_progress" }),
      makeTicket({ id: 3, status: "resolved" }),
      makeTicket({ id: 4, status: "closed" }),
    ]);
    expect(summary).toEqual({
      total: 4,
      open: 1,
      inProgress: 1,
      resolved: 1,
      closed: 1,
      resolvedOrClosed: 2,
      resolutionRate: 50,
    });
  });

  it("computes incident summary including active and high/critical counts", () => {
    const summary = computeIncidentSummary([
      makeIncident({ id: 1, status: "open", severity: "critical" }),
      makeIncident({ id: 2, status: "investigating", severity: "high" }),
      makeIncident({ id: 3, status: "investigating", severity: "low" }),
      makeIncident({ id: 4, status: "resolved", severity: "critical" }),
    ]);
    expect(summary).toEqual({
      total: 4,
      open: 1,
      investigating: 2,
      resolved: 1,
      closed: 0,
      active: 3,
      highOrCriticalActive: 2,
    });
  });

  it("computes status, priority, and top queue distributions accurately", () => {
    const tickets = [
      makeTicket({ id: 1, status: "open", priority: "urgent", queue: "Billing" }),
      makeTicket({ id: 2, status: "open", priority: "high", queue: "Billing" }),
      makeTicket({ id: 3, status: "resolved", priority: "low", queue: "Tech" }),
      makeTicket({ id: 4, status: "closed", priority: null, queue: null }),
    ];

    const statusDist = computeStatusDistribution(tickets);
    expect(statusDist.find((s) => s.status === "open")?.percentage).toBe(50);
    expect(statusDist.find((s) => s.status === "in_progress")?.count).toBe(0);

    const priorityDist = computePriorityBreakdown(tickets);
    expect(priorityDist.find((p) => p.key === "urgent")?.count).toBe(1);
    expect(priorityDist.find((p) => p.key === "unassigned")?.count).toBe(1);

    const queues = computeQueueBreakdown(tickets, 2);
    expect(queues).toHaveLength(2);
    expect(queues[0].label).toBe("Billing");
    expect(queues[0].count).toBe(2);
  });

  it("buckets daily ticket created and resolved counts in UTC", () => {
    const now = new Date("2026-12-31T12:00:00Z");
    const tickets = [
      makeTicket({
        id: 1,
        status: "open",
        created_at: "2026-12-31T08:00:00Z",
        updated_at: "2026-12-31T09:00:00Z",
      }),
      makeTicket({
        id: 2,
        status: "resolved",
        created_at: "2026-12-29T10:00:00Z",
        updated_at: "2026-12-30T15:00:00Z",
      }),
      makeTicket({
        id: 3,
        status: "closed",
        created_at: "2026-11-01T10:00:00Z",
        updated_at: "2026-12-31T05:00:00Z",
      }),
    ];

    const trend = computeTicketTrend(tickets, 7, now);
    expect(trend).toHaveLength(7);
    expect(trend[4]).toMatchObject({ dateKey: "2026-12-29", created: 1, resolved: 0 });
    expect(trend[5]).toMatchObject({ dateKey: "2026-12-30", created: 0, resolved: 1 });
    expect(trend[6]).toMatchObject({ dateKey: "2026-12-31", created: 1, resolved: 1 });
  });
});
