import {
  Activity,
  AlertCircle,
  ArrowRight,
  BookOpen,
  Clock,
  Cpu,
  Layers,
  Lock,
  RefreshCw,
  Server,
  Sparkles,
  Ticket,
} from "lucide-react";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";

import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Modal } from "@/components/ui/Modal";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/hooks/useAuth";
import { useOverviewData } from "@/hooks/useOverviewData";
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
    detail: "TF-IDF + balanced LinearSVC routing",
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
    detail: "Multilingual MiniLM cosine similarity search",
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

interface ActivityEntry {
  id: string;
  kind: "ticket" | "incident";
  title: string;
  subtitle: string;
  status: string;
  timestamp: string;
}

export function OverviewPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const overview = useOverviewData(user?.role);
  const [showApiModal, setShowApiModal] = useState(false);

  const openTicketsCount = useMemo(() => {
    if (overview.tickets.status !== "ready") return null;
    return overview.tickets.data.filter((t) => t.status === "open").length;
  }, [overview.tickets]);

  const activeIncidentsCount = useMemo(() => {
    if (overview.incidents.status !== "ready") return null;
    return overview.incidents.data.filter(
      (inc) => inc.status === "open" || inc.status === "investigating",
    ).length;
  }, [overview.incidents]);

  const recentActivity = useMemo<ActivityEntry[]>(() => {
    const items: ActivityEntry[] = [];
    if (overview.tickets.status === "ready") {
      for (const ticket of overview.tickets.data.slice(0, 6)) {
        items.push({
          id: `ticket-${ticket.id}`,
          kind: "ticket",
          title: ticket.subject,
          subtitle: ticket.queue ? `Queue: ${ticket.queue}` : "Unassigned queue",
          status: ticket.status,
          timestamp: ticket.updated_at,
        });
      }
    }
    if (overview.incidents.status === "ready") {
      for (const incident of overview.incidents.data.slice(0, 4)) {
        items.push({
          id: `incident-${incident.id}`,
          kind: "incident",
          title: incident.title,
          subtitle: incident.severity
            ? `Severity: ${formatLabel(incident.severity)}`
            : "Incident record",
          status: incident.status,
          timestamp: incident.last_seen_at,
        });
      }
    }
    return items
      .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
      .slice(0, 6);
  }, [overview.tickets, overview.incidents]);

  const firstName = user?.full_name.trim().split(/\s+/)[0] || "there";
  const ticketsAtCap =
    overview.tickets.status === "ready" && overview.tickets.data.length >= 100;
  const incidentsAtCap =
    overview.incidents.status === "ready" && overview.incidents.data.length >= 100;

  return (
    <div className="animate-fade-in-up space-y-6">
      {/* Header / Welcome banner */}
      <section className="relative overflow-hidden rounded-2xl border border-line bg-surface p-6 shadow-[var(--shadow-card)] sm:p-7">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 h-64 w-64 rounded-full bg-indigo-500/8 blur-3xl"
        />
        <div className="relative flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
          <div className="max-w-2xl">
            <div className="mb-2.5 flex flex-wrap items-center gap-2">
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
            <h2 className="text-2xl font-semibold tracking-tight text-ink">
              Welcome back, {firstName}
            </h2>
            <p className="mt-1.5 text-sm leading-relaxed text-ink-muted">
              Monitor live support records, review discovered incidents, and
              coordinate IntelliDesk X&apos;s classification, semantic retrieval,
              and grounded RAG pipelines from one workspace.
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap items-center gap-2.5">
            <Button
              variant="secondary"
              size="md"
              leftIcon={
                <RefreshCw
                  className={`h-4 w-4 ${overview.isRefreshing ? "animate-spin" : ""}`}
                />
              }
              onClick={overview.refresh}
              disabled={overview.isRefreshing}
            >
              Refresh data
            </Button>
            <Button
              variant="primary"
              size="md"
              leftIcon={<Cpu className="h-4 w-4" />}
              onClick={() => setShowApiModal(true)}
            >
              API capabilities
            </Button>
          </div>
        </div>
        {overview.lastUpdated && (
          <p className="relative mt-4 flex items-center gap-1.5 text-[11px] text-ink-subtle">
            <Clock className="h-3.5 w-3.5" />
            Last synced at{" "}
            <span className="tabular-nums font-medium text-ink-muted">
              {overview.lastUpdated.toLocaleTimeString()}
            </span>
            <span className="mx-1">·</span>
            Metrics reflect live records returned by your backend (no simulated data).
          </p>
        )}
      </section>

      {/* KPI Row — strictly real backend values */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {/* Tickets loaded */}
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-ink-muted">
              Tickets Loaded
            </span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent-soft text-accent">
              <Ticket className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3">
            {overview.tickets.status === "loading" ? (
              <Skeleton className="h-8 w-20" />
            ) : overview.tickets.status === "ready" ? (
              <p className="tabular-nums text-2xl font-semibold tracking-tight text-ink">
                {overview.tickets.data.length}
                {ticketsAtCap && <span className="text-base text-ink-muted">+</span>}
              </p>
            ) : (
              <p className="text-sm font-medium text-ink-muted">Unavailable</p>
            )}
          </div>
          <p className="mt-1.5 text-[11px] text-ink-muted">
            {overview.tickets.status === "error"
              ? "Could not load /api/v1/tickets"
              : ticketsAtCap
                ? "Showing first 100 tickets returned"
                : user?.role === "customer"
                  ? "Tickets owned by your account"
                  : "From GET /api/v1/tickets"}
          </p>
        </Card>

        {/* Open tickets */}
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-ink-muted">Open Tickets</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-warning-soft text-warning">
              <Layers className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3">
            {overview.tickets.status === "loading" ? (
              <Skeleton className="h-8 w-20" />
            ) : openTicketsCount !== null ? (
              <p className="tabular-nums text-2xl font-semibold tracking-tight text-ink">
                {openTicketsCount}
              </p>
            ) : (
              <p className="text-sm font-medium text-ink-muted">Unavailable</p>
            )}
          </div>
          <p className="mt-1.5 text-[11px] text-ink-muted">
            {overview.tickets.status === "ready"
              ? "Status 'open' in loaded ticket batch"
              : "Awaiting ticket API response"}
          </p>
        </Card>

        {/* Active incidents */}
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-ink-muted">
              Active Incidents
            </span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-info-soft text-info">
              <Activity className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3">
            {overview.incidents.status === "loading" ? (
              <Skeleton className="h-8 w-20" />
            ) : overview.incidents.status === "forbidden" ? (
              <p className="flex items-center gap-1.5 text-sm font-medium text-ink-muted">
                <Lock className="h-3.5 w-3.5" />
                Restricted
              </p>
            ) : activeIncidentsCount !== null ? (
              <p className="tabular-nums text-2xl font-semibold tracking-tight text-ink">
                {activeIncidentsCount}
                {incidentsAtCap && <span className="text-base text-ink-muted">+</span>}
              </p>
            ) : (
              <p className="text-sm font-medium text-ink-muted">Unavailable</p>
            )}
          </div>
          <p className="mt-1.5 text-[11px] text-ink-muted">
            {overview.incidents.status === "forbidden"
              ? "Available to agents and admins"
              : overview.incidents.status === "error"
                ? "Could not load /api/v1/incidents"
                : "Open or investigating status"}
          </p>
        </Card>

        {/* API health */}
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-ink-muted">
              Backend Status
            </span>
            <div
              className={`flex h-8 w-8 items-center justify-center rounded-lg ${
                overview.health.status === "error"
                  ? "bg-danger-soft text-danger"
                  : "bg-success-soft text-success"
              }`}
            >
              <Server className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3">
            {overview.health.status === "loading" ? (
              <Skeleton className="h-8 w-24" />
            ) : overview.health.status === "ready" ? (
              <p className="text-2xl font-semibold tracking-tight text-ink">
                {formatLabel(overview.health.data?.status ?? "healthy")}
              </p>
            ) : (
              <p className="text-sm font-medium text-danger">Unreachable</p>
            )}
          </div>
          <p className="mt-1.5 text-[11px] text-ink-muted">
            Live probe from GET /health
          </p>
        </Card>
      </section>

      {/* Main content grid */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Ticket Activity */}
        <Card className="xl:col-span-2">
          <CardHeader
            title="Ticket Activity"
            description="Recent tickets returned directly from GET /api/v1/tickets"
            action={
              <Button
                variant="ghost"
                size="sm"
                rightIcon={<ArrowRight className="h-3.5 w-3.5" />}
                onClick={() => navigate("/tickets")}
              >
                Module status
              </Button>
            }
          />
          <CardContent>
            {overview.tickets.status === "loading" && (
              <div className="space-y-3">
                {[0, 1, 2, 3].map((row) => (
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
                icon={<AlertCircle className="h-5 w-5 text-danger" />}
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
                  icon={<Ticket className="h-5 w-5" />}
                  title="No tickets found yet"
                  description="Your database returned zero tickets for this account. Create tickets through POST /api/v1/tickets or wait for the upcoming Tickets workspace UI."
                />
              )}

            {overview.tickets.status === "ready" &&
              overview.tickets.data.length > 0 && (
                <div className="-mx-5 overflow-x-auto">
                  <table className="w-full min-w-[540px] text-left text-xs">
                    <thead>
                      <tr className="border-b border-line bg-canvas/70 text-[11px] font-medium text-ink-muted">
                        <th className="px-5 py-2.5">Subject</th>
                        <th className="px-3 py-2.5">Queue</th>
                        <th className="px-3 py-2.5">Priority</th>
                        <th className="px-3 py-2.5">Status</th>
                        <th className="px-5 py-2.5 text-right">Updated</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-line/70">
                      {overview.tickets.data.slice(0, 6).map((ticket) => (
                        <tr
                          key={ticket.id}
                          className="transition-colors hover:bg-canvas/80"
                        >
                          <td className="max-w-[240px] truncate px-5 py-3 font-medium text-ink">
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
                          <td className="tabular-nums px-5 py-3 text-right text-ink-muted">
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

        {/* Quick Actions */}
        <Card>
          <CardHeader
            title="Quick Actions"
            description="Navigate available views and inspect live API contracts"
          />
          <CardContent className="space-y-2.5">
            <button
              type="button"
              onClick={() => setShowApiModal(true)}
              className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-line bg-surface p-3 text-left transition-all hover:border-indigo-200 hover:bg-accent-soft/50"
            >
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent-soft text-accent">
                <Cpu className="h-4 w-4" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold text-ink">Inspect AI endpoints</p>
                <p className="text-[11px] text-ink-muted">
                  View live FastAPI service routes
                </p>
              </div>
              <ArrowRight className="h-4 w-4 text-ink-subtle" />
            </button>

            <button
              type="button"
              onClick={() => navigate("/intelligence")}
              className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-line bg-surface p-3 text-left transition-all hover:border-line-strong hover:bg-surface-subtle"
            >
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-info-soft text-info">
                <Sparkles className="h-4 w-4" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold text-ink">Intelligence studio</p>
                <p className="text-[11px] text-ink-muted">
                  Upcoming unified analysis UI
                </p>
              </div>
              <ArrowRight className="h-4 w-4 text-ink-subtle" />
            </button>

            <button
              type="button"
              onClick={() => navigate("/incidents")}
              className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-line bg-surface p-3 text-left transition-all hover:border-line-strong hover:bg-surface-subtle"
            >
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-warning-soft text-warning">
                <Activity className="h-4 w-4" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold text-ink">Incident discovery</p>
                <p className="text-[11px] text-ink-muted">
                  Upcoming DBSCAN triage workspace
                </p>
              </div>
              <ArrowRight className="h-4 w-4 text-ink-subtle" />
            </button>

            <button
              type="button"
              onClick={() => navigate("/knowledge-base")}
              className="flex w-full cursor-pointer items-center gap-3 rounded-xl border border-line bg-surface p-3 text-left transition-all hover:border-line-strong hover:bg-surface-subtle"
            >
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-success-soft text-success">
                <BookOpen className="h-4 w-4" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold text-ink">Knowledge Base</p>
                <p className="text-[11px] text-ink-muted">
                  Upcoming pgvector RAG console
                </p>
              </div>
              <ArrowRight className="h-4 w-4 text-ink-subtle" />
            </button>
          </CardContent>
        </Card>
      </div>

      {/* Secondary row: Incidents, Intelligence, Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Incident Discovery section */}
        <Card>
          <CardHeader
            title="Incident Discovery"
            description="DBSCAN-grouped incidents from GET /api/v1/incidents"
          />
          <CardContent>
            {overview.incidents.status === "loading" && (
              <div className="space-y-3">
                <Skeleton className="h-12 w-full rounded-lg" />
                <Skeleton className="h-12 w-full rounded-lg" />
              </div>
            )}

            {overview.incidents.status === "forbidden" && (
              <EmptyState
                icon={<Lock className="h-5 w-5" />}
                title="Role-restricted section"
                description="Incident discovery records are visible to support agents and administrators only."
              />
            )}

            {overview.incidents.status === "error" && (
              <EmptyState
                icon={<AlertCircle className="h-5 w-5 text-danger" />}
                title="Unable to load incidents"
                description={
                  overview.incidents.error ??
                  "The backend incidents endpoint did not respond."
                }
              />
            )}

            {overview.incidents.status === "ready" &&
              overview.incidents.data.length === 0 && (
                <EmptyState
                  icon={<Activity className="h-5 w-5" />}
                  title="No incidents recorded"
                  description="Administrators can trigger automated clustering via POST /api/v1/incidents/discover when enough unassigned tickets exist."
                />
              )}

            {overview.incidents.status === "ready" &&
              overview.incidents.data.length > 0 && (
                <ul className="space-y-2.5">
                  {overview.incidents.data.slice(0, 4).map((incident) => (
                    <li
                      key={incident.id}
                      className="rounded-lg border border-line/80 bg-canvas/50 p-3"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="truncate text-xs font-semibold text-ink">
                          {incident.title}
                        </p>
                        <Badge variant={statusBadgeVariant(incident.status)} dot>
                          {formatLabel(incident.status)}
                        </Badge>
                      </div>
                      <div className="mt-1.5 flex items-center justify-between text-[11px] text-ink-muted">
                        <span>
                          {incident.severity
                            ? `Severity: ${formatLabel(incident.severity)}`
                            : "Severity unset"}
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

        {/* Intelligence Activity section */}
        <Card>
          <CardHeader
            title="Intelligence Activity"
            description="No telemetry log endpoint connected yet"
          />
          <CardContent>
            <EmptyState
              icon={<Sparkles className="h-5 w-5 text-accent" />}
              title="Ready for real inference metrics"
              description="Individual prediction, retrieval, and RAG APIs are active on the backend, but no aggregate analysis-history endpoint exists yet — so no charts or accuracy figures are fabricated here."
              action={
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setShowApiModal(true)}
                >
                  View active AI APIs
                </Button>
              }
            />
          </CardContent>
        </Card>

        {/* Recent Activity layout */}
        <Card>
          <CardHeader
            title="Recent Activity"
            description="Chronological updates from loaded records"
          />
          <CardContent>
            {(overview.tickets.status === "loading" ||
              overview.incidents.status === "loading") && (
              <div className="space-y-3">
                {[0, 1, 2].map((i) => (
                  <div key={i} className="flex gap-3">
                    <Skeleton className="h-7 w-7 rounded-full" />
                    <div className="flex-1 space-y-1.5">
                      <Skeleton className="h-3.5 w-3/4" />
                      <Skeleton className="h-3 w-1/2" />
                    </div>
                  </div>
                ))}
              </div>
            )}

            {overview.tickets.status !== "loading" &&
              overview.incidents.status !== "loading" &&
              recentActivity.length === 0 && (
                <EmptyState
                  icon={<Clock className="h-5 w-5" />}
                  title="No recent activity"
                  description="Once tickets or incidents exist in your workspace, updates will appear chronologically here."
                />
              )}

            {recentActivity.length > 0 && (
              <ul className="space-y-3">
                {recentActivity.map((item) => (
                  <li key={item.id} className="flex items-start gap-3">
                    <div
                      className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${
                        item.kind === "incident"
                          ? "bg-info-soft text-info"
                          : "bg-accent-soft text-accent"
                      }`}
                    >
                      {item.kind === "incident" ? (
                        <Activity className="h-3.5 w-3.5" />
                      ) : (
                        <Ticket className="h-3.5 w-3.5" />
                      )}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-xs font-medium text-ink">
                        {item.title}
                      </p>
                      <p className="mt-0.5 text-[11px] text-ink-muted">
                        {item.subtitle} · {formatLabel(item.status)}
                      </p>
                    </div>
                    <span className="tabular-nums shrink-0 text-[11px] text-ink-subtle">
                      {formatRelativeTime(item.timestamp)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      {/* API Capabilities Modal */}
      <Modal
        isOpen={showApiModal}
        onClose={() => setShowApiModal(false)}
        title="Backend AI & Intelligence Endpoints"
        description="Real FastAPI endpoints already implemented in this repository."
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
              <Badge variant="success">Live</Badge>
            </li>
          ))}
        </ul>
      </Modal>
    </div>
  );
}
