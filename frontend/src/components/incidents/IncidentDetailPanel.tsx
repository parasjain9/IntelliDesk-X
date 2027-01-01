import {
  AlertCircle,
  Calendar,
  Clock,
  Hash,
  Info,
  Layers,
  Link2,
  Plus,
  RefreshCw,
  Save,
  Ticket,
  Trash2,
  Unlink,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { incidentsApi } from "@/api/incidentsApi";
import { ticketsApi } from "@/api/ticketsApi";
import {
  INCIDENT_SEVERITY_OPTIONS,
  INCIDENT_STATUS_OPTIONS,
  fromDateTimeLocalValue,
  incidentSeverityBadgeVariant,
  incidentStatusBadgeVariant,
  toDateTimeLocalValue,
} from "@/components/incidents/incidentBadges";
import {
  ticketPriorityBadgeVariant,
  ticketStatusBadgeVariant,
} from "@/components/tickets/ticketBadges";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Skeleton } from "@/components/ui/Skeleton";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type {
  IncidentDetailResponse,
  IncidentResponse,
  IncidentSeverity,
  IncidentStatus,
} from "@/types/incident";
import type { TicketResponse } from "@/types/ticket";
import { formatLabel, formatRelativeTime } from "@/utils/formatters";

interface IncidentDetailPanelProps {
  incidentId: number | null;
  currentUser: UserResponse | null;
  onClose: () => void;
  onUpdated: (incident: IncidentResponse) => void;
  onDeleted: (incidentId: number) => void;
}

function formatDateTime(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function IncidentDetailPanel({
  incidentId,
  currentUser,
  onClose,
  onUpdated,
  onDeleted,
}: IncidentDetailPanelProps) {
  const [detail, setDetail] = useState<IncidentDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Edit form state (admin only)
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState<IncidentStatus>("open");
  const [severity, setSeverity] = useState<IncidentSeverity | "">("");
  const [clusterLabel, setClusterLabel] = useState("");
  const [firstSeenAt, setFirstSeenAt] = useState("");
  const [lastSeenAt, setLastSeenAt] = useState("");
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  // Ticket relationship state (admin linking/unlinking)
  const [availableTickets, setAvailableTickets] = useState<TicketResponse[]>([]);
  const [selectedTicketId, setSelectedTicketId] = useState("");
  const [linkingTicket, setLinkingTicket] = useState(false);
  const [unlinkingTicketId, setUnlinkingTicketId] = useState<number | null>(null);
  const [ticketActionError, setTicketActionError] = useState<string | null>(null);

  const isAdmin = currentUser?.role === "admin";

  const hydrateForm = useCallback((record: IncidentDetailResponse) => {
    setTitle(record.title);
    setDescription(record.description ?? "");
    setStatus(record.status);
    setSeverity(record.severity ?? "");
    setClusterLabel(
      record.cluster_label !== null ? String(record.cluster_label) : "",
    );
    setFirstSeenAt(toDateTimeLocalValue(record.first_seen_at));
    setLastSeenAt(toDateTimeLocalValue(record.last_seen_at));
  }, []);

  const fetchDetail = useCallback(async () => {
    if (incidentId === null) return;
    setLoading(true);
    setLoadError(null);
    setActionError(null);
    setTicketActionError(null);
    setConfirmDelete(false);
    try {
      const record = await incidentsApi.getById(incidentId);
      setDetail(record);
      hydrateForm(record);
    } catch (error) {
      const normalized = error as ApiError;
      setLoadError(normalized.message || "Unable to load incident details.");
    } finally {
      setLoading(false);
    }
  }, [incidentId, hydrateForm]);

  const fetchUnlinkedTickets = useCallback(async () => {
    if (!isAdmin || incidentId === null) return;
    try {
      const recentTickets = await ticketsApi.list({ limit: 100 });
      setAvailableTickets(
        recentTickets.filter((ticket) => ticket.incident_id === null),
      );
    } catch {
      // Optional quick-picker; admins can still enter a ticket ID directly.
      setAvailableTickets([]);
    }
  }, [isAdmin, incidentId]);

  useEffect(() => {
    if (incidentId === null) {
      setDetail(null);
      return;
    }
    setSelectedTicketId("");
    void fetchDetail();
    void fetchUnlinkedTickets();
  }, [incidentId, fetchDetail, fetchUnlinkedTickets]);

  useEffect(() => {
    if (incidentId === null) return;

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !saving && !deleting) {
        onClose();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = "";
    };
  }, [incidentId, saving, deleting, onClose]);

  if (incidentId === null) return null;

  const isDirty = Boolean(
    detail &&
      (title.trim() !== detail.title ||
        (description.trim() || null) !== (detail.description ?? null) ||
        status !== detail.status ||
        (severity || null) !== (detail.severity ?? null) ||
        (clusterLabel.trim() ? Number.parseInt(clusterLabel.trim(), 10) : null) !==
          (detail.cluster_label ?? null) ||
        firstSeenAt !== toDateTimeLocalValue(detail.first_seen_at) ||
        lastSeenAt !== toDateTimeLocalValue(detail.last_seen_at)),
  );

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!detail || !isAdmin) return;
    setActionError(null);

    const trimmedTitle = title.trim();
    if (!trimmedTitle) {
      setActionError("Title cannot be empty.");
      return;
    }

    let parsedCluster: number | null = null;
    if (clusterLabel.trim()) {
      const candidate = Number(clusterLabel.trim());
      if (!Number.isInteger(candidate)) {
        setActionError("Cluster label must be a whole integer.");
        return;
      }
      parsedCluster = candidate;
    }

    const firstIso = fromDateTimeLocalValue(firstSeenAt);
    const lastIso = fromDateTimeLocalValue(lastSeenAt);
    if (!firstIso || !lastIso) {
      setActionError("Both first seen and last seen timestamps are required.");
      return;
    }
    if (new Date(lastIso) < new Date(firstIso)) {
      setActionError("Last seen time cannot be earlier than first seen time.");
      return;
    }

    setSaving(true);
    try {
      const updated = await incidentsApi.update(detail.id, {
        title: trimmedTitle,
        description: description.trim() || null,
        status,
        severity: severity || null,
        cluster_label: parsedCluster,
        first_seen_at: firstIso,
        last_seen_at: lastIso,
      });
      const merged: IncidentDetailResponse = {
        ...updated,
        tickets: detail.tickets,
      };
      setDetail(merged);
      hydrateForm(merged);
      onUpdated(updated);
    } catch (error) {
      const normalized = error as ApiError;
      setActionError(
        normalized.message || "Unable to save incident changes. Please try again.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!detail || !isAdmin) return;
    setActionError(null);
    setDeleting(true);
    try {
      await incidentsApi.remove(detail.id);
      onDeleted(detail.id);
      onClose();
    } catch (error) {
      const normalized = error as ApiError;
      setActionError(
        normalized.message || "Unable to delete this incident. Please try again.",
      );
      setConfirmDelete(false);
    } finally {
      setDeleting(false);
    }
  }

  async function handleLinkTicket(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!detail || !isAdmin) return;
    setTicketActionError(null);

    const numericId = Number(selectedTicketId.trim());
    if (!Number.isInteger(numericId) || numericId <= 0) {
      setTicketActionError("Select or enter a valid positive ticket ID.");
      return;
    }

    setLinkingTicket(true);
    try {
      const linked = await incidentsApi.linkTicket(detail.id, numericId);
      setDetail((prev) =>
        prev ? { ...prev, tickets: [linked, ...prev.tickets] } : prev,
      );
      setAvailableTickets((prev) =>
        prev.filter((ticket) => ticket.id !== linked.id),
      );
      setSelectedTicketId("");
    } catch (error) {
      const normalized = error as ApiError;
      setTicketActionError(
        normalized.message || "Unable to link this ticket to the incident.",
      );
    } finally {
      setLinkingTicket(false);
    }
  }

  async function handleUnlinkTicket(ticketId: number) {
    if (!detail || !isAdmin) return;
    setTicketActionError(null);
    setUnlinkingTicketId(ticketId);
    try {
      await incidentsApi.unlinkTicket(detail.id, ticketId);
      const removedTicket = detail.tickets.find((item) => item.id === ticketId);
      setDetail((prev) =>
        prev
          ? {
              ...prev,
              tickets: prev.tickets.filter((item) => item.id !== ticketId),
            }
          : prev,
      );
      if (removedTicket) {
        setAvailableTickets((prev) => [
          { ...removedTicket, incident_id: null },
          ...prev,
        ]);
      }
    } catch (error) {
      const normalized = error as ApiError;
      setTicketActionError(
        normalized.message || "Unable to unlink this ticket from the incident.",
      );
    } finally {
      setUnlinkingTicketId(null);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="incident-detail-title"
    >
      <div
        className="fixed inset-0 bg-slate-950/45 backdrop-blur-[2px] transition-opacity"
        onClick={() => {
          if (!saving && !deleting) onClose();
        }}
        aria-hidden="true"
      />

      <div className="animate-fade-in-up relative z-10 flex h-full w-full max-w-2xl flex-col border-l border-line bg-surface shadow-[var(--shadow-elevated)]">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-line px-6 py-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-md bg-surface-subtle px-2 py-0.5 font-mono text-[11px] font-medium text-ink-secondary">
                <Hash className="h-3 w-3" aria-hidden="true" />
                {incidentId}
              </span>
              {detail && (
                <>
                  <Badge variant={incidentStatusBadgeVariant(detail.status)} dot>
                    {formatLabel(detail.status)}
                  </Badge>
                  <Badge variant={incidentSeverityBadgeVariant(detail.severity)}>
                    {detail.severity ? formatLabel(detail.severity) : "No severity"}
                  </Badge>
                  {detail.cluster_label !== null && (
                    <Badge variant="accent">Cluster #{detail.cluster_label}</Badge>
                  )}
                </>
              )}
            </div>
            <h2
              id="incident-detail-title"
              className="mt-2.5 text-base font-semibold tracking-[-0.015em] text-ink"
            >
              {detail ? detail.title : "Incident Details"}
            </h2>
          </div>

          <button
            type="button"
            onClick={() => {
              if (!saving && !deleting) onClose();
            }}
            aria-label="Close incident details"
            className="cursor-pointer rounded-md p-1.5 text-ink-muted transition-colors hover:bg-surface-subtle hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          {loading ? (
            <div className="space-y-4" aria-label="Loading incident details">
              <Skeleton className="h-20 w-full rounded-lg" />
              <Skeleton className="h-28 w-full rounded-lg" />
              <Skeleton className="h-32 w-full rounded-lg" />
            </div>
          ) : loadError ? (
            <div className="rounded-lg border border-rose-200 bg-danger-soft p-5 text-center" role="alert">
              <AlertCircle className="mx-auto h-5 w-5 text-danger" aria-hidden="true" />
              <p className="mt-2 text-sm font-semibold text-rose-900">
                Failed to load incident
              </p>
              <p className="mt-1 text-xs text-rose-800">{loadError}</p>
              <Button
                variant="secondary"
                size="sm"
                className="mt-3"
                onClick={() => void fetchDetail()}
                leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
              >
                Try again
              </Button>
            </div>
          ) : detail ? (
            <>
              {actionError && (
                <div
                  role="alert"
                  className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs text-rose-800"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{actionError}</span>
                </div>
              )}

              {/* Read-only Description */}
              {!isAdmin && (
                <section>
                  <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
                    Description
                  </h3>
                  <div className="mt-2 rounded-lg border border-line bg-canvas/70 px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap text-ink-secondary">
                    {detail.description ?? "No description provided."}
                  </div>
                </section>
              )}

              {/* Metadata grid */}
              <section>
                <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
                  Timeline &amp; Metadata
                </h3>
                <dl className="mt-2 grid grid-cols-1 gap-3 rounded-lg border border-line bg-surface p-3.5 sm:grid-cols-2">
                  <div className="flex items-center gap-2.5">
                    <Clock className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                    <div className="min-w-0">
                      <dt className="text-[11px] text-ink-muted">First Seen</dt>
                      <dd className="truncate text-xs font-medium text-ink">
                        {formatDateTime(detail.first_seen_at)}
                      </dd>
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <Clock className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                    <div className="min-w-0">
                      <dt className="text-[11px] text-ink-muted">Last Seen</dt>
                      <dd className="truncate text-xs font-medium text-ink">
                        {formatDateTime(detail.last_seen_at)} (
                        {formatRelativeTime(detail.last_seen_at)})
                      </dd>
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <Layers className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                    <div className="min-w-0">
                      <dt className="text-[11px] text-ink-muted">Cluster Label</dt>
                      <dd className="truncate text-xs font-medium text-ink">
                        {detail.cluster_label !== null
                          ? `Cluster #${detail.cluster_label}`
                          : "Manual / Unclustered"}
                      </dd>
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5">
                    <Calendar className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                    <div className="min-w-0">
                      <dt className="text-[11px] text-ink-muted">Last Updated</dt>
                      <dd className="truncate text-xs font-medium text-ink">
                        {formatDateTime(detail.updated_at)}
                      </dd>
                    </div>
                  </div>
                </dl>
              </section>

              {/* Edit Form (Admin only) */}
              {isAdmin ? (
                <section>
                  <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
                    Update Incident
                  </h3>
                  <form
                    id="update-incident-form"
                    onSubmit={handleSave}
                    className="mt-2 space-y-4 rounded-lg border border-line bg-canvas/40 p-4"
                  >
                    <Input
                      label="Title"
                      name="detail-title"
                      value={title}
                      onChange={(event) => setTitle(event.target.value)}
                      maxLength={255}
                    />

                    <div className="flex flex-col gap-1.5">
                      <label
                        htmlFor="detail-incident-description"
                        className="text-xs font-medium text-ink"
                      >
                        Description
                      </label>
                      <textarea
                        id="detail-incident-description"
                        name="description"
                        rows={3}
                        placeholder="Summarize impact and investigation notes..."
                        value={description}
                        onChange={(event) => setDescription(event.target.value)}
                        className="w-full resize-y rounded-lg border border-line bg-surface px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                      />
                    </div>

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                      <div className="flex flex-col gap-1.5">
                        <label
                          htmlFor="detail-incident-status"
                          className="text-xs font-medium text-ink"
                        >
                          Status
                        </label>
                        <select
                          id="detail-incident-status"
                          name="status"
                          value={status}
                          onChange={(event) =>
                            setStatus(event.target.value as IncidentStatus)
                          }
                          className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                        >
                          {INCIDENT_STATUS_OPTIONS.map((option) => (
                            <option key={option.value} value={option.value}>
                              {option.label}
                            </option>
                          ))}
                        </select>
                      </div>

                      <div className="flex flex-col gap-1.5">
                        <label
                          htmlFor="detail-incident-severity"
                          className="text-xs font-medium text-ink"
                        >
                          Severity
                        </label>
                        <select
                          id="detail-incident-severity"
                          name="severity"
                          value={severity}
                          onChange={(event) =>
                            setSeverity(event.target.value as IncidentSeverity | "")
                          }
                          className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                        >
                          <option value="">Unset</option>
                          {INCIDENT_SEVERITY_OPTIONS.map((option) => (
                            <option key={option.value} value={option.value}>
                              {option.label}
                            </option>
                          ))}
                        </select>
                      </div>

                      <Input
                        label="Cluster Label"
                        name="detail-cluster-label"
                        type="number"
                        step="1"
                        placeholder="Optional"
                        value={clusterLabel}
                        onChange={(event) => setClusterLabel(event.target.value)}
                      />
                    </div>

                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <Input
                        label="First Seen"
                        name="detail-first-seen"
                        type="datetime-local"
                        value={firstSeenAt}
                        onChange={(event) => setFirstSeenAt(event.target.value)}
                      />
                      <Input
                        label="Last Seen"
                        name="detail-last-seen"
                        type="datetime-local"
                        value={lastSeenAt}
                        onChange={(event) => setLastSeenAt(event.target.value)}
                      />
                    </div>
                  </form>
                </section>
              ) : (
                <div className="flex items-start gap-2.5 rounded-lg border border-line bg-surface-subtle/70 px-3.5 py-3 text-xs text-ink-secondary">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
                  <span>
                    Read-only view. Agents can inspect incidents and linked tickets.
                    Administrators manage incident updates, ticket links, and deletion.
                  </span>
                </div>
              )}

              {/* Linked Tickets Relationship */}
              <section>
                <div className="flex items-center justify-between gap-2">
                  <h3 className="flex items-center gap-1.5 text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
                    <Link2 className="h-3.5 w-3.5" aria-hidden="true" />
                    Linked Tickets ({detail.tickets.length})
                  </h3>
                </div>

                {ticketActionError && (
                  <div
                    role="alert"
                    className="mt-2 flex items-start gap-2 rounded-lg border border-rose-200 bg-danger-soft px-3 py-2 text-xs text-rose-800"
                  >
                    <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>{ticketActionError}</span>
                  </div>
                )}

                {isAdmin && (
                  <form
                    onSubmit={handleLinkTicket}
                    className="mt-2.5 flex flex-col gap-2 rounded-lg border border-line bg-canvas/50 p-3 sm:flex-row sm:items-center"
                  >
                    <input
                      type="number"
                      min="1"
                      step="1"
                      list="unlinked-tickets-datalist"
                      aria-label="Ticket ID to link"
                      placeholder={
                        availableTickets.length > 0
                          ? "Enter or pick an unlinked ticket ID..."
                          : "Enter ticket ID to link..."
                      }
                      value={selectedTicketId}
                      onChange={(event) => {
                        setSelectedTicketId(event.target.value);
                        if (ticketActionError) setTicketActionError(null);
                      }}
                      className="h-9 flex-1 rounded-lg border border-line bg-surface px-3 text-xs text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                    />
                    <datalist id="unlinked-tickets-datalist">
                      {availableTickets.map((ticket) => (
                        <option
                          key={ticket.id}
                          value={String(ticket.id)}
                          label={`#${ticket.id} — ${ticket.subject}`}
                        />
                      ))}
                    </datalist>
                    <Button
                      type="submit"
                      size="sm"
                      variant="secondary"
                      isLoading={linkingTicket}
                      disabled={!selectedTicketId.trim()}
                      leftIcon={<Plus className="h-3.5 w-3.5" />}
                    >
                      Link Ticket
                    </Button>
                  </form>
                )}

                <div className="mt-3 space-y-2">
                  {detail.tickets.length === 0 ? (
                    <div className="rounded-lg border border-dashed border-line bg-canvas/40 px-4 py-6 text-center">
                      <Ticket className="mx-auto h-5 w-5 text-ink-subtle" aria-hidden="true" />
                      <p className="mt-1.5 text-xs font-medium text-ink">
                        No tickets linked yet
                      </p>
                      <p className="mt-0.5 text-[11px] text-ink-muted">
                        {isAdmin
                          ? "Link an existing unassigned ticket ID above."
                          : "Administrators can link related support tickets here."}
                      </p>
                    </div>
                  ) : (
                    detail.tickets.map((ticket) => (
                      <div
                        key={ticket.id}
                        className="flex flex-col justify-between gap-2 rounded-lg border border-line bg-surface p-3 sm:flex-row sm:items-center"
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-[11px] font-medium text-ink-subtle">
                              #{ticket.id}
                            </span>
                            <p className="truncate text-xs font-semibold text-ink">
                              {ticket.subject}
                            </p>
                          </div>
                          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                            <Badge variant={ticketStatusBadgeVariant(ticket.status)} dot>
                              {formatLabel(ticket.status)}
                            </Badge>
                            <Badge variant={ticketPriorityBadgeVariant(ticket.priority)}>
                              {ticket.priority ? formatLabel(ticket.priority) : "Unset"}
                            </Badge>
                            {ticket.queue && (
                              <span className="text-[11px] text-ink-muted">
                                {ticket.queue}
                              </span>
                            )}
                          </div>
                        </div>

                        {isAdmin && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => void handleUnlinkTicket(ticket.id)}
                            isLoading={unlinkingTicketId === ticket.id}
                            aria-label={`Unlink ticket #${ticket.id}`}
                            leftIcon={<Unlink className="h-3.5 w-3.5" />}
                            className="shrink-0 text-ink-muted hover:bg-danger-soft hover:text-danger"
                          >
                            Unlink
                          </Button>
                        )}
                      </div>
                    ))
                  )}
                </div>
              </section>
            </>
          ) : null}
        </div>

        {/* Footer */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-canvas/70 px-6 py-3.5">
          <div>
            {isAdmin &&
              detail &&
              (confirmDelete ? (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-medium text-danger">
                    Delete? Linked tickets are preserved.
                  </span>
                  <Button
                    variant="danger"
                    size="sm"
                    onClick={() => void handleDelete()}
                    isLoading={deleting}
                  >
                    Confirm Delete
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setConfirmDelete(false)}
                    disabled={deleting}
                  >
                    Cancel
                  </Button>
                </div>
              ) : (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setConfirmDelete(true)}
                  disabled={saving}
                  leftIcon={<Trash2 className="h-3.5 w-3.5 text-danger" />}
                  className="text-danger hover:bg-danger-soft hover:text-danger"
                >
                  Delete Incident
                </Button>
              ))}
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={onClose}
              disabled={saving || deleting}
            >
              Close
            </Button>
            {isAdmin && detail && (
              <Button
                type="submit"
                form="update-incident-form"
                size="sm"
                isLoading={saving}
                disabled={!isDirty || deleting}
                leftIcon={<Save className="h-3.5 w-3.5" />}
              >
                Save Changes
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
