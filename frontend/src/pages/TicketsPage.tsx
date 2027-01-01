import {
  AlertCircle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  FolderOpen,
  Plus,
  RefreshCw,
  Search,
  Ticket,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { ticketsApi } from "@/api/ticketsApi";
import { CreateTicketModal } from "@/components/tickets/CreateTicketModal";
import {
  COMMON_QUEUE_SUGGESTIONS,
  TICKET_PRIORITY_OPTIONS,
  TICKET_STATUS_OPTIONS,
  ticketPriorityBadgeVariant,
  ticketStatusBadgeVariant,
} from "@/components/tickets/ticketBadges";
import { TicketDetailPanel } from "@/components/tickets/TicketDetailPanel";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";
import type {
  TicketPriority,
  TicketResponse,
  TicketStatus,
  TicketSummaryResponse,
} from "@/types/ticket";
import { formatLabel, formatRelativeTime } from "@/utils/formatters";

const PAGE_SIZE_OPTIONS = [10, 20, 50] as const;

export function TicketsPage() {
  const { user } = useAuth();
  const { showToast } = useToast();

  // Filters & pagination state
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<TicketStatus | "">("");
  const [priorityFilter, setPriorityFilter] = useState<TicketPriority | "">("");
  const [queueFilter, setQueueFilter] = useState("");
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState<number>(20);

  // Data state
  const [tickets, setTickets] = useState<TicketResponse[]>([]);
  const [totalCount, setTotalCount] = useState<number | null>(null);
  const [summary, setSummary] = useState<TicketSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);

  // Modal / Drawer state
  const [createOpen, setCreateOpen] = useState(false);
  const [selectedTicket, setSelectedTicket] = useState<TicketResponse | null>(null);

  // Debounce search query input to avoid excessive API calls while typing
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(0);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const fetchSummary = useCallback(async () => {
    setSummaryLoading(true);
    setSummaryError(null);
    try {
      const data = await ticketsApi.summary();
      setSummary(data);
    } catch (error) {
      const normalized = error as ApiError;
      setSummaryError(normalized.message || "Unable to load ticket summary.");
    } finally {
      setSummaryLoading(false);
    }
  }, []);

  const fetchTickets = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const result = await ticketsApi.listWithTotal({
        skip: page * pageSize,
        limit: pageSize,
        status: statusFilter || undefined,
        priority: priorityFilter || undefined,
        queue: queueFilter.trim() || undefined,
        q: debouncedSearch || undefined,
      });
      setTickets(result.items);
      setTotalCount(result.total);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(normalized.message || "Unable to load tickets.");
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, statusFilter, priorityFilter, queueFilter, debouncedSearch]);

  useEffect(() => {
    void fetchSummary();
  }, [fetchSummary]);

  useEffect(() => {
    void fetchTickets();
  }, [fetchTickets]);

  const handleRefresh = useCallback(() => {
    void fetchSummary();
    void fetchTickets();
  }, [fetchSummary, fetchTickets]);

  const hasActiveFilters = Boolean(
    debouncedSearch || statusFilter || priorityFilter || queueFilter.trim(),
  );

  function handleClearFilters() {
    setSearchInput("");
    setDebouncedSearch("");
    setStatusFilter("");
    setPriorityFilter("");
    setQueueFilter("");
    setPage(0);
  }

  function handleTicketCreated(created: TicketResponse) {
    showToast({
      variant: "success",
      title: "Ticket created",
      description: `Ticket #${created.id} has been saved to the support queue.`,
    });
    setPage(0);
    handleRefresh();
  }

  function handleTicketUpdated(updated: TicketResponse) {
    setSelectedTicket(updated);
    setTickets((prev) =>
      prev.map((item) => (item.id === updated.id ? updated : item)),
    );
    showToast({
      variant: "success",
      title: "Ticket updated",
      description: `Changes to ticket #${updated.id} have been saved.`,
    });
    void fetchSummary();
    void fetchTickets();
  }

  function handleTicketDeleted(ticketId: number) {
    showToast({
      variant: "info",
      title: "Ticket deleted",
      description: `Ticket #${ticketId} was permanently removed.`,
    });
    // If deleting the last row on a later page, step back one page cleanly.
    if (tickets.length === 1 && page > 0) {
      setPage((prev) => Math.max(0, prev - 1));
    } else {
      void fetchTickets();
    }
    void fetchSummary();
  }

  const startIndex = tickets.length > 0 ? page * pageSize + 1 : 0;
  const endIndex = page * pageSize + tickets.length;
  const hasPrevPage = page > 0;
  const hasNextPage =
    totalCount !== null ? endIndex < totalCount : tickets.length === pageSize;
  const totalPages =
    totalCount !== null ? Math.max(1, Math.ceil(totalCount / pageSize)) : null;

  const isCustomer = user?.role === "customer";

  const summaryCards = [
    {
      label: "Total Tickets",
      value: summary?.total,
      hint:
        summary && summary.closed > 0
          ? `${summary.closed} closed`
          : isCustomer
            ? "Submitted by you"
            : "All visible tickets",
      icon: Ticket,
      tone: "text-accent bg-accent-soft",
    },
    {
      label: "Open",
      value: summary?.open,
      hint: "Awaiting triage or action",
      icon: FolderOpen,
      tone: "text-amber-700 bg-warning-soft",
    },
    {
      label: "In Progress",
      value: summary?.in_progress,
      hint: "Actively being investigated",
      icon: Clock,
      tone: "text-sky-700 bg-info-soft",
    },
    {
      label: "Resolved",
      value: summary?.resolved,
      hint: "Verified resolution recorded",
      icon: CheckCircle2,
      tone: "text-teal-700 bg-success-soft",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-[22px] font-semibold tracking-[-0.025em] text-ink">
              Tickets
            </h2>
            {totalCount !== null && (
              <Badge variant="neutral" className="font-mono">
                {totalCount} {hasActiveFilters ? "matched" : "total"}
              </Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            {isCustomer
              ? "Submit new support requests and track the status of your tickets."
              : "Search, filter, triage, and resolve customer support tickets from PostgreSQL."}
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
                className={loading || summaryLoading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"}
              />
            }
          >
            Refresh
          </Button>
          <Button
            size="sm"
            onClick={() => setCreateOpen(true)}
            leftIcon={<Plus className="h-4 w-4" />}
          >
            New Ticket
          </Button>
        </div>
      </div>

      {/* Summary KPI row */}
      <section aria-label="Ticket summary">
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
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {summaryCards.map((card) => {
              const Icon = card.icon;
              return (
                <Card key={card.label} className="overflow-hidden">
                  <CardContent className="p-4 sm:p-5">
                    <div className="flex items-start justify-between gap-3">
                      <p className="text-xs font-medium text-ink-muted">
                        {card.label}
                      </p>
                      <div
                        className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${card.tone}`}
                      >
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </div>
                    </div>
                    {summaryLoading && card.value === undefined ? (
                      <Skeleton className="mt-3 h-7 w-16" />
                    ) : (
                      <p className="mt-2.5 text-2xl font-semibold tracking-[-0.025em] text-ink tabular-nums">
                        {card.value ?? 0}
                      </p>
                    )}
                    <p className="mt-1 text-[11.5px] text-ink-subtle">{card.hint}</p>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        )}
      </section>

      {/* Filter Toolbar + Table Card */}
      <Card className="overflow-hidden">
        {/* Toolbar */}
        <div className="border-b border-line bg-canvas/50 p-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
            {/* Search */}
            <div className="relative md:col-span-5">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-ink-subtle"
                aria-hidden="true"
              />
              <input
                type="search"
                aria-label="Search tickets"
                placeholder="Search subject or description..."
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                className="h-9.5 w-full rounded-lg border border-line bg-surface pr-3.5 pl-9 text-sm text-ink placeholder:text-ink-subtle transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              />
            </div>

            {/* Status */}
            <div className="md:col-span-2">
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(event) => {
                  setStatusFilter(event.target.value as TicketStatus | "");
                  setPage(0);
                }}
                className="h-9.5 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              >
                <option value="">All statuses</option>
                {TICKET_STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Priority */}
            <div className="md:col-span-2">
              <select
                aria-label="Filter by priority"
                value={priorityFilter}
                onChange={(event) => {
                  setPriorityFilter(event.target.value as TicketPriority | "");
                  setPage(0);
                }}
                className="h-9.5 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              >
                <option value="">All priorities</option>
                {TICKET_PRIORITY_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>

            {/* Queue */}
            <div className="flex gap-2 md:col-span-3">
              <input
                type="text"
                aria-label="Filter by queue"
                list="filter-ticket-queue-suggestions"
                placeholder="Filter by queue..."
                value={queueFilter}
                onChange={(event) => {
                  setQueueFilter(event.target.value);
                  setPage(0);
                }}
                className="h-9.5 w-full min-w-0 rounded-lg border border-line bg-surface px-3 text-sm text-ink placeholder:text-ink-subtle transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              />
              <datalist id="filter-ticket-queue-suggestions">
                {COMMON_QUEUE_SUGGESTIONS.map((item) => (
                  <option key={item} value={item} />
                ))}
              </datalist>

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

        {/* Table Content */}
        {errorMessage ? (
          <div className="p-8 text-center" role="alert">
            <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-lg bg-danger-soft text-danger">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="text-sm font-semibold text-ink">
              Failed to load tickets
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs text-ink-muted">
              {errorMessage}
            </p>
            <Button
              variant="secondary"
              size="sm"
              className="mt-4"
              onClick={() => void fetchTickets()}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
            >
              Try again
            </Button>
          </div>
        ) : loading ? (
          <div className="divide-y divide-line p-4" aria-label="Loading tickets">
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
                  <Skeleton className="h-5 w-20 rounded-full" />
                  <Skeleton className="h-5 w-16 rounded-full" />
                </div>
              </div>
            ))}
          </div>
        ) : tickets.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={<Ticket className="h-5 w-5" aria-hidden="true" />}
              title={
                hasActiveFilters
                  ? "No tickets match your filters"
                  : "No tickets yet"
              }
              description={
                hasActiveFilters
                  ? "Try clearing your search term or relaxing the status, priority, or queue filters."
                  : "Create your first customer support ticket to start tracking and resolving issues."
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
                ) : (
                  <Button
                    size="sm"
                    onClick={() => setCreateOpen(true)}
                    leftIcon={<Plus className="h-4 w-4" />}
                  >
                    New Ticket
                  </Button>
                )
              }
            />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] border-collapse text-left">
              <thead>
                <tr className="border-b border-line bg-canvas/70 text-[11px] font-semibold tracking-[0.05em] text-ink-muted uppercase">
                  <th scope="col" className="px-5 py-3">
                    Ticket
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Priority
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Queue
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Updated
                  </th>
                  <th scope="col" className="px-5 py-3 text-right">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {tickets.map((ticket) => (
                  <tr
                    key={ticket.id}
                    onClick={() => setSelectedTicket(ticket)}
                    className="group cursor-pointer transition-colors duration-150 hover:bg-canvas/70"
                  >
                    <td className="max-w-md px-5 py-3.5">
                      <div className="flex items-start gap-2.5">
                        <span className="mt-0.5 shrink-0 font-mono text-[11px] font-medium text-ink-subtle tabular-nums">
                          #{ticket.id}
                        </span>
                        <div className="min-w-0">
                          <p className="truncate text-[13.5px] font-medium text-ink transition-colors group-hover:text-accent">
                            {ticket.subject}
                          </p>
                          <p className="mt-0.5 truncate text-xs text-ink-muted">
                            {ticket.description}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <Badge
                        variant={ticketStatusBadgeVariant(ticket.status)}
                        dot
                      >
                        {formatLabel(ticket.status)}
                      </Badge>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <Badge variant={ticketPriorityBadgeVariant(ticket.priority)}>
                        {ticket.priority ? formatLabel(ticket.priority) : "Unset"}
                      </Badge>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <span className="text-xs text-ink-secondary">
                        {ticket.queue ?? "—"}
                      </span>
                    </td>
                    <td className="px-4 py-3.5 whitespace-nowrap">
                      <span className="text-xs text-ink-muted tabular-nums">
                        {formatRelativeTime(ticket.updated_at)}
                      </span>
                    </td>
                    <td className="px-5 py-3.5 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={(event) => {
                          event.stopPropagation();
                          setSelectedTicket(ticket);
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

        {/* Pagination Footer */}
        {!errorMessage && (tickets.length > 0 || page > 0) && (
          <div className="flex flex-col items-center justify-between gap-3 border-t border-line bg-canvas/40 px-5 py-3 sm:flex-row">
            <div className="flex items-center gap-3 text-xs text-ink-muted">
              <span className="tabular-nums">
                {tickets.length > 0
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

      {/* Modals / Drawers */}
      <CreateTicketModal
        isOpen={createOpen}
        onClose={() => setCreateOpen(false)}
        onCreated={handleTicketCreated}
      />

      <TicketDetailPanel
        ticket={selectedTicket}
        currentUser={user}
        onClose={() => setSelectedTicket(null)}
        onUpdated={handleTicketUpdated}
        onDeleted={handleTicketDeleted}
      />
    </div>
  );
}
