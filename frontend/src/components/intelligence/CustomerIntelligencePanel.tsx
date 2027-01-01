import { Info, Repeat, UserCheck, Users } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import type { IntelligenceOverviewResponse } from "@/types/intelligence";

interface CustomerIntelligencePanelProps {
  overview: IntelligenceOverviewResponse;
}

export function CustomerIntelligencePanel({
  overview,
}: CustomerIntelligencePanelProps) {
  const { tickets, customer_intelligence: ci } = overview;

  return (
    <div className="space-y-5">
      {/* KPI row */}
      <div className="grid grid-cols-2 gap-3.5 xl:grid-cols-4">
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-muted">Total Ticket Volume</p>
            <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
              {tickets.total}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-muted">Created (Last 7 Days)</p>
            <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
              {tickets.recent_7d_count}
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-muted">Resolution Rate</p>
            <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
              {tickets.resolution_rate_pct.toFixed(1)}%
            </p>
            <p className="mt-0.5 text-[11px] text-ink-subtle">
              Resolved + closed / total
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-muted">Unlinked to Incidents</p>
            <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
              {tickets.unassigned_to_incident_count}
            </p>
            <p className="mt-0.5 text-[11px] text-ink-subtle">
              Eligible for DBSCAN clustering
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Recurring exact subjects */}
      <Card>
        <CardHeader
          title="Recurring Issue Patterns (Exact Subjects)"
          description="Repeated ticket subjects appearing 2+ times in PostgreSQL. For semantic grouping, use Incident Discovery."
        />
        <CardContent className="pt-0">
          {ci.recurring_subjects.length === 0 ? (
            <p className="text-xs text-ink-muted">
              No repeated exact ticket subjects found in the current database.
            </p>
          ) : (
            <div className="divide-y divide-line">
              {ci.recurring_subjects.map((item) => (
                <div
                  key={item.subject}
                  className="flex items-center justify-between gap-3 py-2.5"
                >
                  <div className="flex min-w-0 items-center gap-2">
                    <Repeat className="h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
                    <span className="truncate text-xs font-medium text-ink">
                      {item.subject}
                    </span>
                  </div>
                  <Badge variant="warning" className="font-mono">
                    {item.count} tickets
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Customer history & Agent workload */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="overflow-hidden">
          <CardHeader
            title="Customer Issue History (Anonymized)"
            description="Grouped by numeric user ID — no email addresses or PII exposed."
          />
          <CardContent className="p-0">
            {ci.top_customers.length === 0 ? (
              <p className="px-5 pb-5 text-xs text-ink-muted">
                No ticket history recorded yet.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-y border-line bg-canvas/70 text-[10.5px] font-semibold tracking-[0.05em] text-ink-muted uppercase">
                      <th className="px-5 py-2.5">Customer</th>
                      <th className="px-3 py-2.5 text-right">Total</th>
                      <th className="px-3 py-2.5 text-right">Open</th>
                      <th className="px-5 py-2.5 text-right">Resolved</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {ci.top_customers.map((row, idx) => (
                      <tr key={row.customer_id ?? `anon-${idx}`}>
                        <td className="px-5 py-2.5 font-medium text-ink">
                          <span className="inline-flex items-center gap-1.5">
                            <Users className="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
                            {row.customer_id !== null
                              ? `User #${row.customer_id}`
                              : "Anonymous"}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono tabular-nums text-ink">
                          {row.total_tickets}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono tabular-nums text-amber-700">
                          {row.open_tickets}
                        </td>
                        <td className="px-5 py-2.5 text-right font-mono tabular-nums text-teal-700">
                          {row.resolved_tickets}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="overflow-hidden">
          <CardHeader
            title="Support Workload Distribution"
            description="Tickets grouped by assigned agent ID."
          />
          <CardContent className="p-0">
            {ci.agent_workload.length === 0 ? (
              <p className="px-5 pb-5 text-xs text-ink-muted">
                No ticket assignments recorded yet.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-y border-line bg-canvas/70 text-[10.5px] font-semibold tracking-[0.05em] text-ink-muted uppercase">
                      <th className="px-5 py-2.5">Agent</th>
                      <th className="px-3 py-2.5 text-right">Assigned</th>
                      <th className="px-3 py-2.5 text-right">Active</th>
                      <th className="px-5 py-2.5 text-right">Resolved</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {ci.agent_workload.map((row, idx) => (
                      <tr key={row.agent_id ?? `unassigned-${idx}`}>
                        <td className="px-5 py-2.5 font-medium text-ink">
                          <span className="inline-flex items-center gap-1.5">
                            <UserCheck className="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
                            {row.agent_id !== null
                              ? `Agent #${row.agent_id}`
                              : "Unassigned"}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono tabular-nums text-ink">
                          {row.assigned_tickets}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono tabular-nums text-sky-700">
                          {row.active_tickets}
                        </td>
                        <td className="px-5 py-2.5 text-right font-mono tabular-nums text-teal-700">
                          {row.resolved_tickets}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Dataset Limitations */}
      <Card>
        <CardContent className="p-4">
          <div className="flex items-start gap-2.5">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
            <div className="space-y-1.5">
              <p className="text-xs font-semibold text-ink">
                Dataset &amp; Telemetry Limitations
              </p>
              <ul className="list-inside list-disc space-y-1 text-xs text-ink-secondary">
                {overview.dataset_limitations.map((note, idx) => (
                  <li key={idx}>{note}</li>
                ))}
              </ul>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
