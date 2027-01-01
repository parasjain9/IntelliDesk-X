import {
  AlertCircle,
  Calendar,
  Clock,
  FolderKanban,
  Globe,
  Hash,
  Info,
  Link2,
  Save,
  Trash2,
  UserCheck,
  UserRound,
  X,
} from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { ticketsApi } from "@/api/ticketsApi";
import { usersApi } from "@/api/usersApi";
import {
  COMMON_QUEUE_SUGGESTIONS,
  TICKET_PRIORITY_OPTIONS,
  TICKET_STATUS_OPTIONS,
  ticketPriorityBadgeVariant,
  ticketStatusBadgeVariant,
} from "@/components/tickets/ticketBadges";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type {
  TicketPriority,
  TicketResponse,
  TicketStatus,
} from "@/types/ticket";
import { formatLabel, formatRelativeTime } from "@/utils/formatters";

interface TicketDetailPanelProps {
  ticket: TicketResponse | null;
  currentUser: UserResponse | null;
  onClose: () => void;
  onUpdated: (ticket: TicketResponse) => void;
  onDeleted: (ticketId: number) => void;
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

export function TicketDetailPanel({
  ticket,
  currentUser,
  onClose,
  onUpdated,
  onDeleted,
}: TicketDetailPanelProps) {
  const [status, setStatus] = useState<TicketStatus>("open");
  const [priority, setPriority] = useState<TicketPriority | "">("");
  const [queue, setQueue] = useState("");
  const [resolution, setResolution] = useState("");
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Admin ticket assignment state
  const [eligibleAgents, setEligibleAgents] = useState<UserResponse[]>([]);
  const [selectedAssigneeId, setSelectedAssigneeId] = useState<string>("");
  const [assigning, setAssigning] = useState(false);

  const isAdmin = currentUser?.role === "admin";
  const canEdit = Boolean(
    ticket &&
      currentUser &&
      (currentUser.role === "admin" ||
        (currentUser.role === "agent" && ticket.assigned_to_id === currentUser.id)),
  );
  const canDelete = Boolean(ticket && isAdmin);

  useEffect(() => {
    if (!ticket) return;
    setStatus(ticket.status);
    setPriority(ticket.priority ?? "");
    setQueue(ticket.queue ?? "");
    setResolution(ticket.resolution ?? "");
    setSelectedAssigneeId(
      ticket.assigned_to_id !== null ? String(ticket.assigned_to_id) : "",
    );
    setConfirmDelete(false);
    setErrorMessage(null);
    setSaving(false);
    setDeleting(false);
    setAssigning(false);
  }, [ticket]);

  useEffect(() => {
    if (!ticket || !isAdmin) return;
    let active = true;
    usersApi
      .list({ role: "agent", is_active: true, limit: 100 })
      .then((res) => {
        if (active) setEligibleAgents(res.items);
      })
      .catch(() => {
        if (active) setEligibleAgents([]);
      });
    return () => {
      active = false;
    };
  }, [ticket, isAdmin]);

  useEffect(() => {
    if (!ticket) return;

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
  }, [ticket, saving, deleting, onClose]);

  if (!ticket) return null;

  const isDirty =
    status !== ticket.status ||
    (priority || null) !== (ticket.priority ?? null) ||
    (queue.trim() || null) !== (ticket.queue ?? null) ||
    (resolution.trim() || null) !== (ticket.resolution ?? null);

  async function handleSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!ticket || !canEdit) return;
    setErrorMessage(null);
    setSaving(true);

    try {
      const updated = await ticketsApi.update(ticket.id, {
        status,
        priority: priority || null,
        queue: queue.trim() || null,
        resolution: resolution.trim() || null,
      });
      onUpdated(updated);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Unable to save ticket changes. Please try again.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleAssign() {
    if (!ticket || !isAdmin) return;
    setErrorMessage(null);
    const nextAssigneeId = selectedAssigneeId ? Number(selectedAssigneeId) : null;
    if (nextAssigneeId === ticket.assigned_to_id) return;

    setAssigning(true);
    try {
      const updated = await ticketsApi.assign(ticket.id, nextAssigneeId);
      onUpdated(updated);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Unable to update ticket assignment.",
      );
    } finally {
      setAssigning(false);
    }
  }

  async function handleDelete() {
    if (!ticket || !canDelete) return;
    setErrorMessage(null);
    setDeleting(true);

    try {
      await ticketsApi.remove(ticket.id);
      onDeleted(ticket.id);
      onClose();
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Unable to delete this ticket. Please try again.",
      );
      setConfirmDelete(false);
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="ticket-detail-title"
    >
      <div
        className="fixed inset-0 bg-slate-950/45 backdrop-blur-[2px] transition-opacity"
        onClick={() => {
          if (!saving && !deleting) onClose();
        }}
        aria-hidden="true"
      />

      <div className="animate-fade-in-up relative z-10 flex h-full w-full max-w-xl flex-col border-l border-line bg-surface shadow-[var(--shadow-elevated)]">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-line px-6 py-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-md bg-surface-subtle px-2 py-0.5 font-mono text-[11px] font-medium text-ink-secondary">
                <Hash className="h-3 w-3" aria-hidden="true" />
                {ticket.id}
              </span>
              <Badge variant={ticketStatusBadgeVariant(ticket.status)} dot>
                {formatLabel(ticket.status)}
              </Badge>
              <Badge variant={ticketPriorityBadgeVariant(ticket.priority)}>
                {ticket.priority ? formatLabel(ticket.priority) : "No priority"}
              </Badge>
              {ticket.sentiment && (
                <Badge variant="accent">
                  Sentiment: {formatLabel(ticket.sentiment)}
                </Badge>
              )}
            </div>
            <h2
              id="ticket-detail-title"
              className="mt-2.5 text-base font-semibold tracking-[-0.015em] text-ink"
            >
              {ticket.subject}
            </h2>
          </div>

          <button
            type="button"
            onClick={() => {
              if (!saving && !deleting) onClose();
            }}
            aria-label="Close ticket details"
            className="cursor-pointer rounded-md p-1.5 text-ink-muted transition-colors hover:bg-surface-subtle hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          {errorMessage && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs text-rose-800"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{errorMessage}</span>
            </div>
          )}

          {/* Description */}
          <section>
            <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
              Description
            </h3>
            <div className="mt-2 rounded-lg border border-line bg-canvas/70 px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap text-ink-secondary">
              {ticket.description}
            </div>
          </section>

          {/* Metadata grid */}
          <section>
            <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
              Ticket Metadata
            </h3>
            <dl className="mt-2 grid grid-cols-1 gap-3 rounded-lg border border-line bg-surface p-3.5 sm:grid-cols-2">
              <div className="flex items-center gap-2.5">
                <FolderKanban className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                <div className="min-w-0">
                  <dt className="text-[11px] text-ink-muted">Queue</dt>
                  <dd className="truncate text-xs font-medium text-ink">
                    {ticket.queue ?? "Unassigned"}
                  </dd>
                </div>
              </div>

              <div className="flex items-center gap-2.5">
                <Globe className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                <div className="min-w-0">
                  <dt className="text-[11px] text-ink-muted">Language</dt>
                  <dd className="truncate text-xs font-medium text-ink">
                    {ticket.language ? ticket.language.toUpperCase() : "—"}
                  </dd>
                </div>
              </div>

              <div className="flex items-center gap-2.5">
                <UserRound className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                <div className="min-w-0">
                  <dt className="text-[11px] text-ink-muted">Created By</dt>
                  <dd className="truncate text-xs font-medium text-ink">
                    {ticket.created_by_id !== null
                      ? `User #${ticket.created_by_id}`
                      : "—"}
                  </dd>
                </div>
              </div>

              <div className="flex items-center gap-2.5">
                <UserCheck className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                <div className="min-w-0">
                  <dt className="text-[11px] text-ink-muted">Assigned Agent</dt>
                  <dd className="truncate text-xs font-medium text-ink">
                    {ticket.assigned_to_id !== null
                      ? `Agent #${ticket.assigned_to_id}`
                      : "Unassigned"}
                  </dd>
                </div>
              </div>

              <div className="flex items-center gap-2.5">
                <Link2 className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                <div className="min-w-0">
                  <dt className="text-[11px] text-ink-muted">Linked Incident</dt>
                  <dd className="truncate text-xs font-medium text-ink">
                    {ticket.incident_id !== null
                      ? `Incident #${ticket.incident_id}`
                      : "None"}
                  </dd>
                </div>
              </div>

              <div className="flex items-center gap-2.5">
                <Calendar className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                <div className="min-w-0">
                  <dt className="text-[11px] text-ink-muted">Created</dt>
                  <dd className="truncate text-xs font-medium text-ink">
                    {formatDateTime(ticket.created_at)}
                  </dd>
                </div>
              </div>

              <div className="flex items-center gap-2.5 sm:col-span-2">
                <Clock className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                <div className="min-w-0">
                  <dt className="text-[11px] text-ink-muted">Last Updated</dt>
                  <dd className="truncate text-xs font-medium text-ink">
                    {formatDateTime(ticket.updated_at)} (
                    {formatRelativeTime(ticket.updated_at)})
                  </dd>
                </div>
              </div>
            </dl>
          </section>

          {/* Ticket Assignment (Admin only) */}
          {isAdmin && (
            <section>
              <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
                Agent Assignment
              </h3>
              <div className="mt-2 flex flex-col gap-2 rounded-lg border border-line bg-canvas/40 p-3.5 sm:flex-row sm:items-center">
                <select
                  aria-label="Assign agent"
                  value={selectedAssigneeId}
                  onChange={(event) => setSelectedAssigneeId(event.target.value)}
                  disabled={assigning}
                  className="h-9.5 flex-1 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none disabled:opacity-60"
                >
                  <option value="">Unassigned</option>
                  {eligibleAgents.map((agent) => (
                    <option key={agent.id} value={String(agent.id)}>
                      {agent.full_name} (#{agent.id})
                    </option>
                  ))}
                </select>
                <Button
                  variant="secondary"
                  size="sm"
                  isLoading={assigning}
                  disabled={
                    (selectedAssigneeId ? Number(selectedAssigneeId) : null) ===
                    ticket.assigned_to_id
                  }
                  onClick={() => void handleAssign()}
                >
                  {selectedAssigneeId ? "Save Assignment" : "Unassign"}
                </Button>
              </div>
            </section>
          )}

          {/* Actions / RBAC-aware edit form */}
          {canEdit ? (
            <section>
              <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
                Update Ticket
              </h3>
              <form
                id="update-ticket-form"
                onSubmit={handleSave}
                className="mt-2 space-y-4 rounded-lg border border-line bg-canvas/40 p-4"
              >
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="flex flex-col gap-1.5">
                    <label
                      htmlFor="detail-ticket-status"
                      className="text-xs font-medium text-ink"
                    >
                      Status
                    </label>
                    <select
                      id="detail-ticket-status"
                      name="status"
                      value={status}
                      onChange={(event) =>
                        setStatus(event.target.value as TicketStatus)
                      }
                      className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                    >
                      {TICKET_STATUS_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="flex flex-col gap-1.5">
                    <label
                      htmlFor="detail-ticket-priority"
                      className="text-xs font-medium text-ink"
                    >
                      Priority
                    </label>
                    <select
                      id="detail-ticket-priority"
                      name="priority"
                      value={priority}
                      onChange={(event) =>
                        setPriority(event.target.value as TicketPriority | "")
                      }
                      className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                    >
                      <option value="">Unset</option>
                      {TICKET_PRIORITY_OPTIONS.map((option) => (
                        <option key={option.value} value={option.value}>
                          {option.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <Input
                  label="Queue"
                  name="detail-queue"
                  list="detail-ticket-queue-suggestions"
                  placeholder="e.g., Technical Support"
                  value={queue}
                  onChange={(event) => setQueue(event.target.value)}
                  maxLength={100}
                />
                <datalist id="detail-ticket-queue-suggestions">
                  {COMMON_QUEUE_SUGGESTIONS.map((item) => (
                    <option key={item} value={item} />
                  ))}
                </datalist>

                <div className="flex flex-col gap-1.5">
                  <label
                    htmlFor="detail-ticket-resolution"
                    className="text-xs font-medium text-ink"
                  >
                    Resolution Notes
                  </label>
                  <textarea
                    id="detail-ticket-resolution"
                    name="resolution"
                    rows={3}
                    placeholder="Record the verified fix or next steps taken..."
                    value={resolution}
                    onChange={(event) => setResolution(event.target.value)}
                    className="w-full resize-y rounded-lg border border-line bg-surface px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                  />
                </div>
              </form>
            </section>
          ) : (
            <section>
              {ticket.resolution && (
                <div className="mb-4">
                  <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
                    Resolution Notes
                  </h3>
                  <div className="mt-2 rounded-lg border border-teal-200 bg-success-soft/60 px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap text-teal-900">
                    {ticket.resolution}
                  </div>
                </div>
              )}

              <div className="flex items-start gap-2.5 rounded-lg border border-line bg-surface-subtle/70 px-3.5 py-3 text-xs text-ink-secondary">
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
                <span>
                  {currentUser?.role === "agent"
                    ? "Read-only view. Agents can only update tickets assigned directly to them."
                    : "Read-only view. Support agents or administrators handle ticket status updates and resolution notes."}
                </span>
              </div>
            </section>
          )}
        </div>

        {/* Footer Actions */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-canvas/70 px-6 py-3.5">
          <div>
            {canDelete &&
              (confirmDelete ? (
                <div className="flex items-center gap-2">
                  <span className="text-xs font-medium text-danger">
                    Delete permanently?
                  </span>
                  <Button
                    variant="danger"
                    size="sm"
                    onClick={handleDelete}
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
                  Delete Ticket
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
            {canEdit && (
              <Button
                type="submit"
                form="update-ticket-form"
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
