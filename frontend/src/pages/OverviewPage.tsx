import {
  Activity,
  AlertCircle,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Clock,
  Cpu,
  FolderKanban,
  Lock,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Ticket,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { StatusDistributionChart } from "@/components/dashboard/StatusDistributionChart";
import { SvgProgressBar } from "@/components/dashboard/SvgProgressBar";
import { TicketTrendChart } from "@/components/dashboard/TicketTrendChart";
import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/hooks/useAuth";
import { useOverviewData } from "@/hooks/useOverviewData";
import {
  computeIncidentSummary,
  computePriorityBreakdown,
  computeQueueBreakdown,
  computeTicketSummary,
} from "@/utils/dashboardMetrics";
import { formatLabel, formatRelativeTime } from "@/utils/formatters";

function statusBadgeVariant(status: string): BadgeVariant {
  switch (status) {
    case "resolved":
    case "closed":
      return "success";
    case "in_progress":
    case "investigating":
      return "info";
    case "open":
      return "warning";
    default:
      return "neutral";
  }
}

function priorityBadgeVariant(priority: string | null): BadgeVariant {
  switch (priority) {
    case "urgent":
    case "critical":
    case "high":
      return "danger";
    case "medium":
      return "warning";
    case "low":
      return "neutral";
    default:
      return "neutral";
  }
}

const PLATFORM_SERVICES = [
  {
    name: "Queue Classifier",
    method: "POST",
    endpoint: "/api/v1/predictions/queue",
    detail: "TF-IDF + balanced LinearSVC routing (agent / admin)",
  },
  {
    name: "Priority Predictor",
    method: "POST",
    endpoint: "/api/v1/predictions/priority",
    detail: "TF-IDF + balanced LinearSVC (low / medium / high)",
  },
  {
    name: "Sentiment Analyzer",
    method: "POST",
    endpoint: "/api/v1/predictions/sentiment",
    detail: "Pretrained multilingual DistilBERT inference",
  },
  {
    name: "Similar Ticket Retrieval",
    method: "POST",
    endpoint: "/api/v1/predictions/similar-tickets",
    detail: "Multilingual MiniLM cosine similarity search (14,000 train records)",
  },
  {
    name: "Incident Discovery",
    method: "POST",
    endpoint: "/api/v1/incidents/discover",
    detail: "Admin-triggered DBSCAN clustering on unassigned tickets",
  },
  {
    name: "Grounded RAG Assistant",
    method: "POST",
    endpoint: "/api/v1/rag/ask",
    detail: "pgvector retrieval + OpenAI-compatible LLM adapter",
  },
  {
    name: "Unified Orchestrator",
    method: "POST",
    endpoint: "/api/v1/intelligence/analyze",
    detail: "Coordinated ticket analysis with isolated failure handling",
  },
];

const PIPELINE_CAPABILITIES = [
  { label: "Classification & Routing", detail: "Queue, priority & sentiment" },
  { label: "Semantic Retrieval", detail: "MiniLM 384-d cosine search" },
  { label: "Grounded RAG & Discovery", detail: "pgvector + DBSCAN clustering" },
];

export function OverviewPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const overview = useOverviewData(user?.role);
  const [showApiModal, setShowApiModal] = useState(false);

  const ticketSummary = useMemo(() => {
    if (overview.tickets.status !== "ready") return null;
    return computeTicketSummary(overview.tickets.data);
  }, [overview.tickets]);

  const incidentSummary = useMemo(() => {
    if (overview.incidents.status !== "ready") return null;
    return computeIncidentSummary(overview.incidents.data);
  }, [overview.incidents]);

  const priorityBreakdown = useMemo(() => {
    if (overview.tickets.status !== "ready") return [];
    return computePriorityBreakdown(overview.tickets.data);
  }, [overview.tickets]);

  const queueBreakdown = useMemo(() => {
    if (overview.tickets.status !== "ready") return [];
    return computeQueueBreakdown(overview.tickets.data, 5);
  }, [overview.tickets]);

  const firstName = user?.full_name.trim().split(/\s+/)[0] || "there";
  const ticketsAtCap =
    overview.tickets.status === "ready" && overview.tickets.data.length >= 100;
  const incidentsAtCap =
    overview.incidents.status === "ready" && overview.incidents.data.length >= 100;

  return (
    <div className="animate-fade-in-up space-y-6">
      {/* Refined hero header — restrained enterprise surface with subtle dot grid */}
      <section className="relative overflow-hidden rounded-2xl border border-line bg-surface shadow-[var(--shadow-card)]">
        <div
          aria-hidden="true"
          className="surface-dot-grid pointer-events-none absolute inset-0 opacity-60 [mask-image:linear-gradient(to_bottom_left,black_10%,transparent_70%)]"
        />
        <div className="relative flex flex-col gap-5 px-6 py-6 md:flex-row md:items-center md:justify-between sm:px-7">
          <div className="max-w-2xl">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <Badge variant="accent" dot>
                {formatLabel(user?.role ?? "customer")} Workspace
              </Badge>
              {overview.health.status === "ready" && (
                <Badge variant="success" dot>
                  API {overview.health.data?.status ?? "healthy"}
                </Badge>
              )}
              {overview.health.status === "error" && (
                <Badge variant="danger" dot>
                  API unreachable
                </Badge>
              )}
              {overview.health.status === "loading" && (
                <Badge variant="neutral">Checking API…</Badge>
              )}
            </div>
            <h2 className="text-[22px] font-semibold leading-tight tracking-[-0.025em] text-ink sm:text-[24px]">
              Welcome back, {firstName}
            </h2>
            <p className="mt-1.5 text-[13.5px] leading-relaxed text-ink-muted">
              Operational visibility across live support tickets, resolution
              velocity, and discovered incidents — powered directly by your
              IntelliDesk X API.
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              className="h-9 px-3.5 text-xs font-semibold"
              leftIcon={
                <RefreshCw
                  className={`h-3.5 w-3.5 ${overview.isRefreshing ? "animate-spin" : ""}`}
                />
              }
              onClick={overview.refresh}
              disabled={overview.isRefreshing}
            >
              Refresh data
            </Button>
            <Button
              variant="primary"
              size="sm"
              className="h-9 px-3.5 text-xs font-semibold"
              leftIcon={<Cpu className="h-3.5 w-3.5" />}
              onClick={() => setShowApiModal(true)}
            >
              API capabilities
            </Button>
          </div>
        </div>

        {/* Hairline metadata bar */}
        <div className="relative flex flex-wrap items-center justify-between gap-2 border-t border-line/75 bg-canvas/55 px-6 py-2.5 text-[11px] text-ink-muted sm:px-7">
          <span className="flex items-center gap-1.5">
            <Clock className="h-3 w-3 text-ink-subtle" aria-hidden="true" />
            {overview.lastUpdated ? (
              <>
                Last synced{" "}
                <span className="tabular-nums font-medium text-ink-secondary">
                  {overview.lastUpdated.toLocaleTimeString()}
                </span>
              </>
            ) : (
              "Syncing live backend records…"
            )}
          </span>
          <span className="text-ink-subtle">
            Live data · GET /api/v1/tickets
            {user?.role === "agent" || user?.role === "admin"
              ? " & /api/v1/incidents"
              : ""}{" "}
            (max 100 records per request)
          </span>
        </div>
      </section>

      {/* Primary KPI cards */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {/* 1. Total Tickets */}
        <Card className="group flex flex-col justify-between p-5 hover:border-line-strong hover:shadow-[var(--shadow-elevated)]">
          <div className="flex items-center justify-between">
            <span className="text-[11.5px] font-medium text-ink-muted">
              Total Tickets
            </span>
            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-accent-soft text-accent ring-1 ring-inset ring-indigo-200/60">
              <Ticket className="h-3.5 w-3.5" aria-hidden="true" />
            </div>
          </div>
          <div className="mt-3.5">
            {overview.tickets.status === "loading" ? (
              <Skeleton className="h-8 w-20" />
            ) : ticketSummary ? (
              <div className="flex items-baseline gap-2">
                <p
                  data-testid="kpi-total-tickets"
                  className="tabular-nums text-[28px] font-semibold leading-none tracking-[-0.03em] text-ink"
                >
                  {ticketSummary.total}
                  {ticketsAtCap && <span className="text-lg text-ink-muted">+</span>}
                </p>
                {ticketSummary.open > 0 && (
                  <Badge variant="warning">{ticketSummary.open} open</Badge>
                )}
              </div>
            ) : (
              <p className="text-sm font-medium text-ink-muted">Unavailable</p>
            )}
          </div>
          <p className="mt-3 border-t border-line/60 pt-2.5 text-[11px] text-ink-muted">
            {overview.tickets.status === "error"
              ? "Could not reach GET /api/v1/tickets"
              : ticketSummary
                ? `${ticketSummary.inProgress} in progress · ${
                    ticketsAtCap ? "capped at 100" : "all loaded"
                  }`
                : user?.role === "customer"
                  ? "Tickets owned by your account"
                  : "From GET /api/v1/tickets"}
          </p>
        </Card>

        {/* 2. Open Incidents */}
        <Card className="group flex flex-col justify-between p-5 hover:border-line-strong hover:shadow-[var(--shadow-elevated)]">
          <div className="flex items-center justify-between">
            <span className="text-[11.5px] font-medium text-ink-muted">
              Open Incidents
            </span>
            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-info-soft text-info ring-1 ring-inset ring-sky-200/60">
              <Activity className="h-3.5 w-3.5" aria-hidden="true" />
            </div>
          </div>
          <div className="mt-3.5">
            {overview.incidents.status === "loading" ? (
              <Skeleton className="h-8 w-20" />
            ) : overview.incidents.status === "forbidden" ? (
              <p
                data-testid="kpi-open-incidents"
                className="flex items-center gap-1.5 text-[15px] font-semibold tracking-[-0.01em] text-ink-secondary"
              >
                <Lock className="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
                Restricted
              </p>
            ) : incidentSummary ? (
              <div className="flex items-baseline gap-2">
                <p
                  data-testid="kpi-open-incidents"
                  className="tabular-nums text-[28px] font-semibold leading-none tracking-[-0.03em] text-ink"
                >
                  {incidentSummary.active}
                  {incidentsAtCap && <span className="text-lg text-ink-muted">+</span>}
                </p>
                {incidentSummary.highOrCriticalActive > 0 && (
                  <Badge variant="danger">
                    {incidentSummary.highOrCriticalActive} high/crit
                  </Badge>
                )}
              </div>
            ) : (
              <p className="text-sm font-medium text-ink-muted">Unavailable</p>
            )}
          </div>
          <p className="mt-3 border-t border-line/60 pt-2.5 text-[11px] text-ink-muted">
            {overview.incidents.status === "forbidden"
              ? "Visible to agents and admins only"
              : overview.incidents.status === "error"
                ? "Could not reach GET /api/v1/incidents"
                : incidentSummary
                  ? `${incidentSummary.open} open · ${incidentSummary.investigating} investigating`
                  : "Open or investigating status"}
          </p>
        </Card>

        {/* 3. Resolved Tickets */}
        <Card className="group flex flex-col justify-between p-5 hover:border-line-strong hover:shadow-[var(--shadow-elevated)]">
          <div className="flex items-center justify-between">
            <span className="text-[11.5px] font-medium text-ink-muted">
              Resolved Tickets
            </span>
            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-success-soft text-success ring-1 ring-inset ring-teal-200/60">
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            </div>
          </div>
          <div className="mt-3.5">
            {overview.tickets.status === "loading" ? (
              <Skeleton className="h-8 w-20" />
            ) : ticketSummary ? (
              <div className="flex items-baseline gap-2">
                <p
                  data-testid="kpi-resolved-tickets"
                  className="tabular-nums text-[28px] font-semibold leading-none tracking-[-0.03em] text-ink"
                >
                  {ticketSummary.resolvedOrClosed}
                </p>
                {ticketSummary.resolutionRate !== null && (
                  <Badge variant="success">
                    {ticketSummary.resolutionRate.toFixed(1)}%
                  </Badge>
                )}
              </div>
            ) : (
              <p className="text-sm font-medium text-ink-muted">Unavailable</p>
            )}
          </div>
          <p className="mt-3 border-t border-line/60 pt-2.5 text-[11px] text-ink-muted">
            {ticketSummary
              ? `${ticketSummary.resolved} resolved · ${ticketSummary.closed} closed`
              : "Awaiting ticket API response"}
          </p>
        </Card>

        {/* 4. AI Activity (intentional telemetry-pending state) */}
        <Card className="group flex flex-col justify-between p-5 hover:border-line-strong hover:shadow-[var(--shadow-elevated)]">
          <div className="flex items-center justify-between">
            <span className="text-[11.5px] font-medium text-ink-muted">
              AI Activity
            </span>
            <div className="flex h-7 w-7 items-center justify-center rounded-md bg-surface-subtle text-ink-secondary ring-1 ring-inset ring-line">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            </div>
          </div>
          <div className="mt-3.5 flex items-baseline gap-2">
            <p
              data-testid="kpi-ai-activity"
              className="text-[15px] font-semibold tracking-[-0.01em] text-ink"
            >
              No telemetry API
            </p>
            <Badge variant="neutral" dot>
              {PLATFORM_SERVICES.length} live
            </Badge>
          </div>
          <p className="mt-3 border-t border-line/60 pt-2.5 text-[11px] text-ink-muted">
            Inference endpoints ready · usage log feed pending
          </p>
        </Card>
      </section>

      {/* Analytics Row: Ticket Trend + Status Distribution */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <TicketTrendChart
          status={overview.tickets.status}
          tickets={overview.tickets.data}
          error={overview.tickets.error}
          onRetry={overview.refresh}
        />
        <StatusDistributionChart
          status={overview.tickets.status}
          tickets={overview.tickets.data}
          error={overview.tickets.error}
        />
      </div>

      {/* Insights Row: Priority Breakdown + Top Queues + Intelligence Pipelines */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Priority breakdown */}
        <Card className="flex flex-col">
          <CardHeader
            title="Priority Breakdown"
            description="Volume distribution by ticket priority"
          />
          <CardContent className="flex-1">
            {overview.tickets.status === "loading" && (
              <div className="space-y-3.5">
                {[0, 1, 2, 3].map((i) => (
                  <Skeleton key={i} className="h-6 w-full" />
                ))}
              </div>
            )}
            {overview.tickets.status === "error" && (
              <EmptyState
                icon={<AlertCircle className="h-4 w-4 text-danger" />}
                title="Priority data unavailable"
                description={overview.tickets.error ?? "Unable to load tickets."}
              />
            )}
            {overview.tickets.status === "ready" &&
              overview.tickets.data.length === 0 && (
                <EmptyState
                  icon={<ShieldAlert className="h-4 w-4" />}
                  title="No priority data yet"
                  description="Create support tickets to view urgency distribution."
                />
              )}
            {overview.tickets.status === "ready" &&
              overview.tickets.data.length > 0 && (
                <ul className="space-y-3.5">
                  {priorityBreakdown.map((item) => (
                    <li key={item.key} className="space-y-1.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-ink">{item.label}</span>
                        <span className="tabular-nums text-ink-muted">
                          <span className="font-semibold text-ink">{item.count}</span>{" "}
                          <span className="text-[11px]">
                            ({item.percentage.toFixed(0)}%)
                          </span>
                        </span>
                      </div>
                      <SvgProgressBar
                        percentage={item.percentage}
                        color={item.color}
                        label={`${item.label} priority`}
                      />
                    </li>
                  ))}
                </ul>
              )}
          </CardContent>
        </Card>

        {/* Top Queues */}
        <Card className="flex flex-col">
          <CardHeader
            title="Top Support Queues"
            description="Most active queues across loaded tickets"
          />
          <CardContent className="flex-1">
            {overview.tickets.status === "loading" && (
              <div className="space-y-3.5">
                {[0, 1, 2, 3].map((i) => (
                  <Skeleton key={i} className="h-6 w-full" />
                ))}
              </div>
            )}
            {overview.tickets.status === "error" && (
              <EmptyState
                icon={<AlertCircle className="h-4 w-4 text-danger" />}
                title="Queue data unavailable"
                description={overview.tickets.error ?? "Unable to load tickets."}
              />
            )}
            {overview.tickets.status === "ready" &&
              overview.tickets.data.length === 0 && (
                <EmptyState
                  icon={<FolderKanban className="h-4 w-4" />}
                  title="No queue assignments yet"
                  description="Queue volume appears once tickets include routing labels."
                />
              )}
            {overview.tickets.status === "ready" &&
              queueBreakdown.length > 0 && (
                <ul className="space-y-3.5">
                  {queueBreakdown.map((item) => (
                    <li key={item.key} className="space-y-1.5">
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="truncate font-medium text-ink">
                          {item.label}
                        </span>
                        <span className="tabular-nums shrink-0 text-ink-muted">
                          <span className="font-semibold text-ink">{item.count}</span>{" "}
                          <span className="text-[11px]">
                            ({item.percentage.toFixed(0)}%)
                          </span>
                        </span>
                      </div>
                      <SvgProgressBar
                        percentage={item.percentage}
                        color={item.color}
                        label={item.label}
                      />
                    </li>
                  ))}
                </ul>
              )}
          </CardContent>
        </Card>

        {/* Intelligence Activity — intentional service inventory + transparent telemetry notice */}
        <Card className="flex flex-col">
          <CardHeader
            title="Intelligence Activity"
            description="Live AI pipelines · telemetry feed pending"
            action={<Badge variant="neutral">API Only</Badge>}
          />
          <CardContent className="flex flex-1 flex-col justify-between gap-4">
            <ul className="divide-y divide-line/70">
              {PIPELINE_CAPABILITIES.map((cap) => (
                <li
                  key={cap.label}
                  className="flex items-center justify-between gap-3 py-2.5 first:pt-0"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-semibold text-ink">
                      {cap.label}
                    </p>
                    <p className="text-[11px] text-ink-muted">{cap.detail}</p>
                  </div>
                  <Badge variant="success" dot>
                    Live
                  </Badge>
                </li>
              ))}
            </ul>

            <div className="rounded-lg border border-line/80 bg-canvas/80 p-3">
              <p className="text-[11px] leading-relaxed text-ink-muted">
                Aggregate usage metrics await{" "}
                <code className="rounded bg-surface px-1 py-0.5 font-mono text-[10px] text-ink-secondary ring-1 ring-line">
                  GET /api/v1/intelligence/activity
                </code>
                . No inference counts are fabricated.
              </p>
              <button
                type="button"
                onClick={() => setShowApiModal(true)}
                className="mt-2 inline-flex cursor-pointer items-center gap-1 text-[11px] font-semibold text-accent transition-colors hover:text-accent-hover"
              >
                Inspect live AI APIs
                <ArrowRight className="h-3 w-3" aria-hidden="true" />
              </button>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Operational Row: Recent Tickets + Recent Incidents */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        {/* Recent Tickets Table */}
        <Card className="overflow-hidden xl:col-span-2">
          <CardHeader
            title="Recent Tickets"
            description="Latest support tickets returned from GET /api/v1/tickets"
            action={
              <Button
                variant="ghost"
                size="sm"
                className="h-7 px-2.5 text-[11.5px]"
                rightIcon={<ArrowRight className="h-3 w-3" />}
                onClick={() => navigate("/tickets")}
              >
                Tickets view
              </Button>
            }
          />
          <CardContent className={overview.tickets.status === "ready" && overview.tickets.data.length > 0 ? "p-0" : "p-5"}>
            {overview.tickets.status === "loading" && (
              <div className="space-y-3">
                {[0, 1, 2, 3, 4].map((row) => (
                  <div key={row} className="flex items-center justify-between gap-4">
                    <Skeleton className="h-4 w-2/5" />
                    <Skeleton className="h-5 w-20 rounded-full" />
                    <Skeleton className="h-4 w-16" />
                  </div>
                ))}
              </div>
            )}

            {overview.tickets.status === "error" && (
              <EmptyState
                icon={<AlertCircle className="h-4 w-4 text-danger" />}
                title="Unable to load tickets"
                description={
                  overview.tickets.error ??
                  "The backend ticket endpoint did not respond."
                }
                action={
                  <Button variant="secondary" size="sm" onClick={overview.refresh}>
                    Retry
                  </Button>
                }
              />
            )}

            {overview.tickets.status === "ready" &&
              overview.tickets.data.length === 0 && (
                <EmptyState
                  icon={<Ticket className="h-4 w-4" />}
                  title="No tickets found yet"
                  description="Your workspace returned zero tickets. Create tickets via POST /api/v1/tickets or check back once customer submissions arrive."
                />
              )}

            {overview.tickets.status === "ready" &&
              overview.tickets.data.length > 0 && (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[540px] text-left text-xs">
                    <thead>
                      <tr className="border-b border-line bg-canvas/70 text-[10.5px] font-semibold tracking-[0.04em] text-ink-muted uppercase">
                        <th className="px-5 py-2.5">Subject</th>
                        <th className="px-3 py-2.5">Queue</th>
                        <th className="px-3 py-2.5">Priority</th>
                        <th className="px-3 py-2.5">Status</th>
                        <th className="px-5 py-2.5 text-right">Updated</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line/65">
                      {overview.tickets.data.slice(0, 7).map((ticket) => (
                        <tr
                          key={ticket.id}
                          className="transition-colors duration-100 hover:bg-canvas/80"
                        >
                          <td className="max-w-[270px] truncate px-5 py-3 font-medium text-ink">
                            {ticket.subject}
                          </td>
                          <td className="px-3 py-3 text-ink-secondary">
                            {ticket.queue ?? "—"}
                          </td>
                          <td className="px-3 py-3">
                            {ticket.priority ? (
                              <Badge variant={priorityBadgeVariant(ticket.priority)}>
                                {formatLabel(ticket.priority)}
                              </Badge>
                            ) : (
                              <span className="text-ink-subtle">—</span>
                            )}
                          </td>
                          <td className="px-3 py-3">
                            <Badge variant={statusBadgeVariant(ticket.status)} dot>
                              {formatLabel(ticket.status)}
                            </Badge>
                          </td>
                          <td className="tabular-nums px-5 py-3 text-right text-[11.5px] text-ink-muted">
                            {formatRelativeTime(ticket.updated_at)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
          </CardContent>
        </Card>

        {/* Recent Incidents + Quick Navigation */}
        <div className="space-y-5">
          <Card>
            <CardHeader
              title="Recent Incidents"
              description="DBSCAN-grouped incidents"
              action={
                (user?.role === "agent" || user?.role === "admin") && (
                  <Button
                    variant="ghost"
                    size="sm"
                    className="h-7 px-2.5 text-[11.5px]"
                    rightIcon={<ArrowRight className="h-3 w-3" />}
                    onClick={() => navigate("/incidents")}
                  >
                    Details
                  </Button>
                )
              }
            />
            <CardContent>
              {overview.incidents.status === "loading" && (
                <div className="space-y-2.5">
                  <Skeleton className="h-14 w-full rounded-lg" />
                  <Skeleton className="h-14 w-full rounded-lg" />
                </div>
              )}

              {overview.incidents.status === "forbidden" && (
                <EmptyState
                  icon={<Lock className="h-4 w-4" />}
                  title="Role-restricted section"
                  description="Incident discovery records are visible to support agents and administrators only."
                />
              )}

              {overview.incidents.status === "error" && (
                <EmptyState
                  icon={<AlertCircle className="h-4 w-4 text-danger" />}
                  title="Unable to load incidents"
                  description={
                    overview.incidents.error ??
                    "The backend incidents endpoint did not respond."
                  }
                  action={
                    <Button variant="secondary" size="sm" onClick={overview.refresh}>
                      Retry
                    </Button>
                  }
                />
              )}

              {overview.incidents.status === "ready" &&
                overview.incidents.data.length === 0 && (
                  <EmptyState
                    icon={<Activity className="h-4 w-4" />}
                    title="No incidents recorded"
                    description="Administrators can trigger automated clustering via POST /api/v1/incidents/discover."
                  />
                )}

              {overview.incidents.status === "ready" &&
                overview.incidents.data.length > 0 && (
                  <ul className="space-y-2">
                    {overview.incidents.data.slice(0, 5).map((incident) => (
                      <li
                        key={incident.id}
                        className="rounded-lg border border-line/80 bg-canvas/50 p-3 transition-colors hover:border-line-strong hover:bg-canvas"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <p className="truncate text-xs font-semibold text-ink">
                            {incident.title}
                          </p>
                          <Badge variant={statusBadgeVariant(incident.status)} dot>
                            {formatLabel(incident.status)}
                          </Badge>
                        </div>
                        <div className="mt-2 flex items-center justify-between text-[11px] text-ink-muted">
                          <span>
                            {incident.severity ? (
                              <Badge variant={priorityBadgeVariant(incident.severity)}>
                                {formatLabel(incident.severity)}
                              </Badge>
                            ) : (
                              "Severity unset"
                            )}
                          </span>
                          <span className="tabular-nums">
                            {formatRelativeTime(incident.last_seen_at)}
                          </span>
                        </div>
                      </li>
                    ))}
                  </ul>
                )}
            </CardContent>
          </Card>

          <Card className="p-4">
            <p className="mb-2.5 px-1 text-[10.5px] font-semibold tracking-[0.08em] text-ink-muted uppercase">
              Planned Modules
            </p>
            <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 xl:grid-cols-1">
              <button
                type="button"
                onClick={() => navigate("/intelligence")}
                className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg border border-line bg-surface px-3 py-2 text-left transition-colors hover:border-line-strong hover:bg-canvas"
              >
                <Sparkles className="h-3.5 w-3.5 shrink-0 text-accent" aria-hidden="true" />
                <span className="flex-1 text-xs font-medium text-ink">
                  Intelligence Studio
                </span>
                <ArrowRight className="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
              </button>
              <button
                type="button"
                onClick={() => navigate("/knowledge-base")}
                className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg border border-line bg-surface px-3 py-2 text-left transition-colors hover:border-line-strong hover:bg-canvas"
              >
                <BookOpen className="h-3.5 w-3.5 shrink-0 text-success" aria-hidden="true" />
                <span className="flex-1 text-xs font-medium text-ink">
                  Knowledge Base &amp; RAG
                </span>
                <ArrowRight className="h-3.5 w-3.5 text-ink-subtle" aria-hidden="true" />
              </button>
            </div>
          </Card>
        </div>
      </div>

      {/* API Capabilities Modal */}
      <Modal
        isOpen={showApiModal}
        onClose={() => setShowApiModal(false)}
        title="Backend AI & Intelligence Endpoints"
        description="Verified FastAPI endpoints implemented in this repository. Aggregate dashboard summary & AI telemetry endpoints are not yet available."
        footer={
          <Button variant="secondary" size="sm" onClick={() => setShowApiModal(false)}>
            Close
          </Button>
        }
      >
        <ul className="divide-y divide-line">
          {PLATFORM_SERVICES.map((svc) => (
            <li key={svc.endpoint} className="flex items-start justify-between gap-3 py-2.5">
              <div className="min-w-0">
                <p className="text-xs font-semibold text-ink">{svc.name}</p>
                <p className="text-[11px] text-ink-muted">{svc.detail}</p>
                <code className="mt-1 inline-block rounded bg-surface-subtle px-1.5 py-0.5 font-mono text-[10px] text-ink-secondary">
                  {svc.method} {svc.endpoint}
                </code>
              </div>
              <Badge variant="success" dot>
                Live
              </Badge>
            </li>
          ))}
        </ul>
      </Modal>
    </div>
  );
}
