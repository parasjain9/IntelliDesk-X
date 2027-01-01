import {
  Activity,
  AlertCircle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  FolderOpen,
  Lock,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { incidentsApi } from "@/api/incidentsApi";
import { SvgProgressBar } from "@/components/dashboard/SvgProgressBar";
import { CreateIncidentModal } from "@/components/incidents/CreateIncidentModal";
import {
  INCIDENT_SEVERITY_OPTIONS,
  INCIDENT_STATUS_OPTIONS,
  incidentSeverityBadgeVariant,
  incidentStatusBadgeVariant,
} from "@/components/incidents/incidentBadges";
import { IncidentDetailPanel } from "@/components/incidents/IncidentDetailPanel";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";
import type {
  IncidentResponse,
  IncidentSeverity,
  IncidentStatus,
  IncidentSummaryResponse,
} from "@/types/incident";
import { formatLabel, formatRelativeTime } from "@/utils/formatters";

const PAGE_SIZE_OPTIONS = [10, 20, 50] as const;

export function IncidentsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();

  const isCustomer = user?.role === "customer";
  const isAdmin = user?.role === "admin";

  // Filters & pagination state
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<IncidentStatus | "">("");
  const [severityFilter, setSeverityFilter] = useState<IncidentSeverity | "">("");
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState<number>(20);

  // Data state
  const [incidents, setIncidents] = useState<IncidentResponse[]>([]);
  const [totalCount, setTotalCount] = useState<number | null>(null);
  const [summary, setSummary] = useState<IncidentSummaryResponse | null>(null);
  const [loading, setLoading] = useState(!isCustomer);
  const [summaryLoading, setSummaryLoading] = useState(!isCustomer);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);

  // Modals / Drawers
  const [createOpen, setCreateOpen] = useState(false);
  const [selectedIncidentId, setSelectedIncidentId] = useState<number | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(0);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const fetchSummary = useCallback(async () => {
    if (isCustomer) return;
    setSummaryLoading(true);
    setSummaryError(null);
    try {
      const data = await incidentsApi.summary();
      setSummary(data);
    } catch (error) {
      const normalized = error as ApiError;
      setSummaryError(normalized.message || "Unable to load incident summary.");
    } finally {
      setSummaryLoading(false);
    }
  }, [isCustomer]);

  const fetchIncidents = useCallback(async () => {
    if (isCustomer) return;
    setLoading(true);
    setErrorMessage(null);
    try {
      const result = await incidentsApi.listWithTotal({
        skip: page * pageSize,
        limit: pageSize,
        status: statusFilter || undefined,
        severity: severityFilter || undefined,
        q: debouncedSearch || undefined,
      });
      setIncidents(result.items);
      setTotalCount(result.total);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(normalized.message || "Unable to load incidents.");
    } finally {
      setLoading(false);
    }
  }, [isCustomer, page, pageSize, statusFilter, severityFilter, debouncedSearch]);

  useEffect(() => {
    if (isCustomer) return;
    void fetchSummary();
  }, [isCustomer, fetchSummary]);

  useEffect(() => {
    if (isCustomer) return;
    void fetchIncidents();
  }, [isCustomer, fetchIncidents]);

  if (isCustomer) {
    return (
      <Card className="mx-auto max-w-xl">
        <CardContent className="p-8 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-surface-subtle text-ink-muted ring-1 ring-inset ring-line">
            <Lock className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-base font-semibold text-ink">
            Restricted to Support Agents &amp; Administrators
          </h2>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-ink-muted">
            Grouped incident records and linked ticket clusters are internal
            operations data. Customer accounts cannot access incident endpoints.
          </p>
        </CardContent>
      </Card>
    );
  }

  const handleRefresh = () => {
    void fetchSummary();
    void fetchIncidents();
  };

  const hasActiveFilters = Boolean(
    debouncedSearch || statusFilter || severityFilter,
  );

  function handleClearFilters() {
    setSearchInput("");
    setDebouncedSearch("");
    setStatusFilter("");
    setSeverityFilter("");
    setPage(0);
  }

  function handleIncidentCreated(created: IncidentResponse) {
    showToast({
      variant: "success",
      title: "Incident created",
      description: `Incident #${created.id} has been recorded.`,
    });
    setPage(0);
    handleRefresh();
  }

  function handleIncidentUpdated(updated: IncidentResponse) {
    setIncidents((prev) =>
      prev.map((item) => (item.id === updated.id ? updated : item)),
    );
    showToast({
      variant: "success",
      title: "Incident updated",
      description: `Changes to incident #${updated.id} have been saved.`,
    });
    void fetchSummary();
    void fetchIncidents();
  }

  function handleIncidentDeleted(incidentId: number) {
    showToast({
      variant: "info",
      title: "Incident deleted",
      description: `Incident #${incidentId} was removed. Linked tickets were preserved.`,
    });
    if (incidents.length === 1 && page > 0) {
      setPage((prev) => Math.max(0, prev - 1));
    } else {
      void fetchIncidents();
    }
    void fetchSummary();
  }

  const startIndex = incidents.length > 0 ? page * pageSize + 1 : 0;
  const endIndex = page * pageSize + incidents.length;
  const hasPrevPage = page > 0;
  const hasNextPage =
    totalCount !== null ? endIndex < totalCount : incidents.length === pageSize;
  const totalPages =
    totalCount !== null ? Math.max(1, Math.ceil(totalCount / pageSize)) : null;

  const summaryCards = [
    {
      label: "Total Incidents",
      value: summary?.total,
      icon: Activity,
      tone: "text-accent bg-accent-soft",
    },
    {
      label: "Open",
      value: summary?.open,
      icon: FolderOpen,
      tone: "text-amber-700 bg-warning-soft",
    },
    {
      label: "Investigating",
      value: summary?.investigating,
      icon: ShieldAlert,
      tone: "text-sky-700 bg-info-soft",
    },
    {
      label: "Resolved",
      value: summary?.resolved,
      icon: CheckCircle2,
      tone: "text-teal-700 bg-success-soft",
    },
    {
      label: "Closed",
      value: summary?.closed,
      icon: CheckCircle2,
      tone: "text-ink-secondary bg-surface-subtle",
    },
  ];

  const severityRows: {
    key: keyof IncidentSummaryResponse["by_severity"];
    label: string;
    color: string;
  }[] = [
    { key: "critical", label: "Critical", color: "#e11d48" },
    { key: "high", label: "High", color: "#f97316" },
    { key: "medium", label: "Medium", color: "#d97706" },
    { key: "low", label: "Low", color: "#64748b" },
    { key: "unset", label: "Unset", color: "#cbd5e1" },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-[22px] font-semibold tracking-[-0.025em] text-ink">
              Incidents
            </h2>
            {totalCount !== null && (
              <Badge variant="neutral" className="font-mono">
                {totalCount} {hasActiveFilters ? "matched" : "total"}
              </Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            Monitor grouped incidents, inspect linked tickets, and track lifecycle
            status from PostgreSQL.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={handleRefresh}
            disabled={loading || summaryLoading}
            leftIcon={
              <RefreshCw
                className={
                  loading || summaryLoading
                    ? "h-3.5 w-3.5 animate-spin"
                    : "h-3.5 w-3.5"
                }
              />
            }
          >
            Refresh
          </Button>
          {isAdmin && (
            <Button
              size="sm"
              onClick={() => setCreateOpen(true)}
              leftIcon={<Plus className="h-4 w-4" />}
            >
              New Incident
            </Button>
          )}
        </div>
      </div>

      {/* Overview KPI Cards + Severity Breakdown */}
      <section aria-label="Incident overview" className="space-y-4">
        {summaryError ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-danger-soft px-4 py-3 text-xs text-rose-800"
          >
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{summaryError}</span>
            </div>
            <Button variant="secondary" size="sm" onClick={() => void fetchSummary()}>
              Retry
            </Button>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 xl:grid-cols-5">
              {summaryCards.map((card) => {
                const Icon = card.icon;
                return (
                  <Card key={card.label} className="overflow-hidden">
                    <CardContent className="p-4">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-medium text-ink-muted">
                          {card.label}
                        </p>
                        <div
                          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${card.tone}`}
                        >
                          <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                        </div>
                      </div>
                      {summaryLoading && card.value === undefined ? (
                        <Skeleton className="mt-2.5 h-7 w-12" />
                      ) : (
                        <p className="mt-2 text-2xl font-semibold tracking-[-0.025em] text-ink tabular-nums">
                          {card.value ?? 0}
                        </p>
                      )}
                    </CardContent>
                  </Card>
                );
              })}
            </div>

            <Card>
              <CardHeader
                title="Severity Breakdown"
                description="Distribution of all incidents across severity levels."
              />
              <CardContent className="pt-0">
                {summaryLoading && !summary ? (
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-5">
                    {Array.from({ length: 5 }).map((_, index) => (
                      <Skeleton key={index} className="h-10 w-full" />
                    ))}
                  </div>
                ) : (
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
                    {severityRows.map((row) => {
                      const count = summary?.by_severity[row.key] ?? 0;
                      const pct =
                        summary && summary.total > 0
                          ? (count / summary.total) * 100
                          : 0;
                      return (
                        <div key={row.key} className="space-y-1.5">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-medium text-ink-secondary">
                              {row.label}
                            </span>
                            <span className="font-mono text-[11px] font-semibold text-ink tabular-nums">
                              {count}
                            </span>
                          </div>
                          <SvgProgressBar
                            percentage={pct}
                            color={row.color}
                            label={`${row.label} severity (${count})`}
                          />
                        </div>
                      );
                    })}
                  </div>
                )}
              </CardContent>
            </Card>
          </>
        )}
      </section>

      {/* Filter Toolbar & Table */}
      <Card className="overflow-hidden">
        <div className="border-b border-line bg-canvas/50 p-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            <div className="relative md:col-span-6">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-ink-subtle"
                aria-hidden="true"
              />
              <input
                type="search"
                aria-label="Search incidents"
                placeholder="Search title or description..."
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                className="h-9.5 w-full rounded-lg border border-line bg-surface pr-3.5 pl-9 text-sm text-ink placeholder:text-ink-subtle transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              />
            </div>

            <div className="md:col-span-3">
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(event) => {
                  setStatusFilter(event.target.value as IncidentStatus | "");
                  setPage(0);
                }}
                className="h-9.5 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              >
                <option value="">All statuses</option>
                {INCIDENT_STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex gap-2 md:col-span-3">
              <select
                aria-label="Filter by severity"
                value={severityFilter}
                onChange={(event) => {
                  setSeverityFilter(event.target.value as IncidentSeverity | "");
                  setPage(0);
                }}
                className="h-9.5 w-full min-w-0 rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              >
                <option value="">All severities</option>
                {INCIDENT_SEVERITY_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>

              {hasActiveFilters && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleClearFilters}
                  aria-label="Clear filters"
                  className="h-9.5 shrink-0 px-2.5 text-ink-muted hover:text-ink"
                >
                  <X className="h-4 w-4" />
                </Button>
              )}
            </div>
          </div>
        </div>

        {errorMessage ? (
          <div className="p-8 text-center" role="alert">
            <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-danger-soft text-danger">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="text-sm font-semibold text-ink">
              Failed to load incidents
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs text-ink-muted">
              {errorMessage}
            </p>
            <Button
              variant="secondary"
              size="sm"
              className="mt-4"
              onClick={() => void fetchIncidents()}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
            >
              Try again
            </Button>
          </div>
        ) : loading ? (
          <div className="divide-y divide-line p-4" aria-label="Loading incidents">
            {Array.from({ length: 5 }).map((_, index) => (
              <div
                key={index}
                className="flex flex-col gap-2 py-3.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="space-y-1.5">
                  <Skeleton className="h-4 w-64 max-w-full" />
                  <Skeleton className="h-3 w-48 max-w-full" />
                </div>
                <div className="flex items-center gap-2">
                  <Skeleton className="h-5 w-24 rounded-full" />
                  <Skeleton className="h-5 w-16 rounded-full" />
                </div>
              </div>
            ))}
          </div>
        ) : incidents.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={<Activity className="h-5 w-5" aria-hidden="true" />}
              title={
                hasActiveFilters
                  ? "No incidents match your filters"
                  : "No incidents recorded yet"
              }
              description={
                hasActiveFilters
                  ? "Try clearing your search term or relaxing the status and severity filters."
                  : isAdmin
                    ? "Create an incident manually or run DBSCAN discovery from the API to group unassigned tickets."
                    : "Grouped incidents will appear here when created or discovered by an administrator."
              }
              action={
                hasActiveFilters ? (
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={handleClearFilters}
                  >
                    Clear filters
                  </Button>
                ) : isAdmin ? (
                  <Button
                    size="sm"
                    onClick={() => setCreateOpen(true)}
                    leftIcon={<Plus className="h-4 w-4" />}
                  >
                    New Incident
                  </Button>
                ) : undefined
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[740px] border-collapse text-left">
              <thead>
                <tr className="border-b border-line bg-canvas/70 text-[11px] font-semibold tracking-[0.05em] text-ink-muted uppercase">
                  <th scope="col" className="px-5 py-3">
                    Incident
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Severity
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Cluster
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Last Seen
                  </th>
                  <th scope="col" className="px-5 py-3 text-right">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {incidents.map((incident) => (
                  <tr
                    key={incident.id}
                    onClick={() => setSelectedIncidentId(incident.id)}
                    className="group cursor-pointer transition-colors duration-150 hover:bg-canvas/70"
                  >
                    <td className="max-w-md px-5 py-3.5">
                      <div className="flex items-start gap-2.5">
                        <span className="mt-0.5 shrink-0 font-mono text-[11px] font-medium text-ink-subtle tabular-nums">
                          #{incident.id}
                        </span>
                        <div className="min-w-0">
                          <p className="truncate text-[13.5px] font-medium text-ink transition-colors group-hover:text-accent">
                            {incident.title}
                          </p>
                          <p className="mt-0.5 truncate text-xs text-ink-muted">
                            {incident.description ?? "No description provided."}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <Badge
                        variant={incidentStatusBadgeVariant(incident.status)}
                        dot
                      >
                        {formatLabel(incident.status)}
                      </Badge>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <Badge
                        variant={incidentSeverityBadgeVariant(incident.severity)}
                      >
                        {incident.severity ? formatLabel(incident.severity) : "Unset"}
                      </Badge>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <span className="font-mono text-xs text-ink-secondary">
                        {incident.cluster_label !== null
                          ? `#${incident.cluster_label}`
                          : "—"}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <span className="text-xs text-ink-muted tabular-nums">
                        {formatRelativeTime(incident.last_seen_at)}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={(event) => {
                          event.stopPropagation();
                          setSelectedIncidentId(incident.id);
                        }}
                        className="cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium text-accent transition-colors hover:bg-accent-soft"
                      >
                        View
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        {!errorMessage && (incidents.length > 0 || page > 0) && (
          <div className="flex flex-col items-center justify-between gap-3 border-t border-line bg-canvas/40 px-5 py-3 sm:flex-row">
            <div className="flex items-center gap-3 text-xs text-ink-muted">
              <span className="tabular-nums">
                {incidents.length > 0
                  ? totalCount !== null
                    ? `Showing ${startIndex}–${endIndex} of ${totalCount}`
                    : `Showing ${startIndex}–${endIndex}`
                  : "No rows on this page"}
              </span>
              <span className="text-line-strong" aria-hidden="true">
                |
              </span>
              <label className="inline-flex items-center gap-1.5">
                <span>Rows</span>
                <select
                  aria-label="Rows per page"
                  value={pageSize}
                  onChange={(event) => {
                    setPageSize(Number(event.target.value));
                    setPage(0);
                  }}
                  className="h-7 rounded-md border border-line bg-surface px-2 text-xs text-ink focus:border-accent focus:outline-none"
                >
                  {PAGE_SIZE_OPTIONS.map((size) => (
                    <option key={size} value={size}>
                      {size}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="flex items-center gap-2">
              {totalPages !== null && (
                <span className="mr-1 text-xs text-ink-muted tabular-nums">
                  Page {page + 1} of {totalPages}
                </span>
              )}
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setPage((prev) => Math.max(0, prev - 1))}
                disabled={!hasPrevPage || loading}
                leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
              >
                Previous
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setPage((prev) => prev + 1)}
                disabled={!hasNextPage || loading}
                rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
              >
                Next
              </Button>
            </div>
          </div>
        )}
      </Card>

      {/* Create Modal (Admin) */}
      {isAdmin && (
        <CreateIncidentModal
          isOpen={createOpen}
          onClose={() => setCreateOpen(false)}
          onCreated={handleIncidentCreated}
        />
      )}

      {/* Detail Drawer */}
      <IncidentDetailPanel
        incidentId={selectedIncidentId}
        currentUser={user}
        onClose={() => setSelectedIncidentId(null)}
        onUpdated={handleIncidentUpdated}
        onDeleted={handleIncidentDeleted}
      />
    </div>
  );
}
