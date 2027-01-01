import {
  AlertCircle,
  AlertTriangle,
  BookOpen,
  Check,
  CheckCircle2,
  Info,
  Sparkles,
} from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { intelligenceApi } from "@/api/intelligenceApi";
import { ticketsApi } from "@/api/ticketsApi";
import { SvgProgressBar } from "@/components/dashboard/SvgProgressBar";
import {
  COMMON_QUEUE_SUGGESTIONS,
  TICKET_PRIORITY_OPTIONS,
  ticketPriorityBadgeVariant,
} from "@/components/tickets/ticketBadges";
import { Badge, type BadgeVariant } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type {
  ComponentStatus,
  IntelligenceResponse,
} from "@/types/intelligence";
import type { TicketPriority, TicketResponse } from "@/types/ticket";
import { formatLabel } from "@/utils/formatters";

interface TicketIntelligencePanelProps {
  currentUser: UserResponse | null;
}

const COMPONENT_LABELS: Record<string, string> = {
  queue: "Queue Classifier",
  priority: "Priority Predictor",
  sentiment: "Sentiment Analyzer",
  similar_tickets: "Similar Tickets",
  rag: "RAG Assistant",
  related_incidents: "Related Incidents",
};

function statusVariant(status: ComponentStatus): BadgeVariant {
  switch (status) {
    case "success":
      return "success";
    case "insufficient_context":
      return "warning";
    case "failed":
      return "danger";
    default:
      return "neutral";
  }
}

export function TicketIntelligencePanel({
  currentUser,
}: TicketIntelligencePanelProps) {
  const { showToast } = useToast();

  const [tickets, setTickets] = useState<TicketResponse[]>([]);
  const [selectedTicketId, setSelectedTicketId] = useState<string>("");
  const [text, setText] = useState("");
  const [topK, setTopK] = useState(5);
  const [threshold, setThreshold] = useState(0.3);

  const [analyzing, setAnalyzing] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [result, setResult] = useState<IntelligenceResponse | null>(null);

  // Manual override state (never mutates ticket status)
  const [overrideQueue, setOverrideQueue] = useState("");
  const [overridePriority, setOverridePriority] = useState<TicketPriority | "">("");
  const [applyingOverride, setApplyingOverride] = useState(false);
  const [overrideError, setOverrideError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    ticketsApi
      .list({ limit: 50 })
      .then((items) => {
        if (active) setTickets(items);
      })
      .catch(() => {
        // Optional picker; agents can always paste text directly.
      });
    return () => {
      active = false;
    };
  }, []);

  const selectedTicket =
    tickets.find((ticket) => String(ticket.id) === selectedTicketId) ?? null;

  const canApplyOverride = Boolean(
    selectedTicket &&
      currentUser &&
      (currentUser.role === "admin" ||
        (currentUser.role === "agent" &&
          selectedTicket.assigned_to_id === currentUser.id)),
  );

  function handleSelectTicket(value: string) {
    setSelectedTicketId(value);
    setOverrideError(null);
    const match = tickets.find((item) => String(item.id) === value);
    if (match) {
      setText(`${match.subject}\n\n${match.description}`.trim());
      setOverrideQueue(match.queue ?? "");
      setOverridePriority(match.priority ?? "");
    }
  }

  async function handleAnalyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = text.trim();
    if (!cleaned) {
      setErrorMessage("Enter or select ticket text to analyze.");
      return;
    }

    setAnalyzing(true);
    setErrorMessage(null);
    setOverrideError(null);
    setResult(null);

    try {
      const response = await intelligenceApi.analyze({
        text: cleaned,
        top_k: topK,
        similarity_threshold: threshold,
      });
      setResult(response);

      // Pre-fill manual override suggestions ONLY if the user can edit.
      if (response.predicted_queue?.predicted_queue) {
        setOverrideQueue(response.predicted_queue.predicted_queue);
      }
      if (response.predicted_priority?.predicted_priority) {
        setOverridePriority(response.predicted_priority.predicted_priority);
      }
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Unable to run ticket intelligence analysis.",
      );
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleApplyOverride() {
    if (!selectedTicket || !canApplyOverride) return;
    setApplyingOverride(true);
    setOverrideError(null);
    try {
      const updated = await ticketsApi.update(selectedTicket.id, {
        queue: overrideQueue.trim() || null,
        priority: overridePriority || null,
      });
      setTickets((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item)),
      );
      showToast({
        variant: "success",
        title: "Classification updated",
        description: `Applied queue/priority override to ticket #${updated.id}. Status was left unchanged.`,
      });
    } catch (error) {
      const normalized = error as ApiError;
      setOverrideError(
        normalized.message || "Unable to apply ticket classification.",
      );
    } finally {
      setApplyingOverride(false);
    }
  }

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader
          title="Ticket Intelligence & Resolution Assistant"
          description="Runs queue, priority, sentiment, similar-ticket retrieval, incident lookup, and grounded RAG via POST /api/v1/intelligence/analyze. AI output is advisory only."
        />
        <CardContent className="pt-0">
          <form onSubmit={handleAnalyze} className="space-y-4">
            <div className="flex flex-col gap-1.5">
              <label
                htmlFor="intel-ticket-picker"
                className="text-xs font-medium text-ink"
              >
                Load Existing Ticket (optional)
              </label>
              <select
                id="intel-ticket-picker"
                value={selectedTicketId}
                onChange={(event) => handleSelectTicket(event.target.value)}
                className="h-9.5 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              >
                <option value="">Analyze custom text</option>
                {tickets.map((ticket) => (
                  <option key={ticket.id} value={String(ticket.id)}>
                    #{ticket.id} — {ticket.subject} ({formatLabel(ticket.status)})
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col gap-1.5">
              <label
                htmlFor="intel-ticket-text"
                className="text-xs font-medium text-ink"
              >
                Ticket Text *
              </label>
              <textarea
                id="intel-ticket-text"
                rows={4}
                placeholder="Paste ticket subject and description to get AI routing suggestions and grounded resolution guidance..."
                value={text}
                onChange={(event) => {
                  setText(event.target.value);
                  if (errorMessage) setErrorMessage(null);
                }}
                maxLength={20000}
                className="w-full resize-y rounded-lg border border-line bg-surface px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              />
            </div>

            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
              <div className="flex flex-wrap items-center gap-4">
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-secondary">
                  <span>Top-K results</span>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    value={topK}
                    onChange={(event) =>
                      setTopK(
                        Math.max(1, Math.min(20, Number(event.target.value) || 1)),
                      )
                    }
                    className="h-9 w-24 rounded-lg border border-line bg-surface px-2.5 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </label>
                <label className="flex flex-col gap-1 text-xs font-medium text-ink-secondary">
                  <span>Min similarity</span>
                  <input
                    type="number"
                    min={0}
                    max={1}
                    step={0.05}
                    value={threshold}
                    onChange={(event) =>
                      setThreshold(
                        Math.max(0, Math.min(1, Number(event.target.value) || 0)),
                      )
                    }
                    className="h-9 w-24 rounded-lg border border-line bg-surface px-2.5 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </label>
              </div>

              <Button
                type="submit"
                size="sm"
                isLoading={analyzing}
                leftIcon={<Sparkles className="h-3.5 w-3.5" />}
              >
                Analyze Ticket
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {errorMessage && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-danger-soft px-4 py-3 text-xs text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{errorMessage}</span>
        </div>
      )}

      {result && (
        <div className="space-y-5">
          {/* Advisory Notice + Component Status Strip */}
          <div className="space-y-3">
            {result.partial_failure && (
              <div
                role="status"
                className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-warning-soft px-4 py-3 text-xs text-amber-900"
              >
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
                <span>
                  Partial analysis completed: one or more AI components failed or
                  were unavailable. Available results are shown below without
                  fabricated fallback values.
                </span>
              </div>
            )}

            <div className="flex flex-wrap items-center gap-2 rounded-xl border border-line bg-surface p-3">
              <span className="mr-1 text-[11px] font-semibold tracking-[0.05em] text-ink-muted uppercase">
                Component Status:
              </span>
              {Object.entries(result.component_status).map(([key, comp]) => (
                <Badge key={key} variant={statusVariant(comp.status)} dot>
                  {COMPONENT_LABELS[key] ?? formatLabel(key)}: {formatLabel(comp.status)}
                </Badge>
              ))}
            </div>
          </div>

          {/* Suggested Classification Cards (Never confirmed automatically) */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <Card>
              <CardHeader
                title="Suggested Queue"
                description="AI suggestion — verify before applying"
              />
              <CardContent className="pt-0">
                {result.predicted_queue ? (
                  <div className="space-y-2">
                    <p className="text-lg font-semibold text-ink">
                      {result.predicted_queue.predicted_queue}
                    </p>
                    <p className="font-mono text-[11px] text-ink-muted">
                      {result.predicted_queue.model_name}
                    </p>
                    <p className="text-[11px] text-ink-subtle">
                      Confidence:{" "}
                      {result.predicted_queue.confidence !== null
                        ? `${(result.predicted_queue.confidence * 100).toFixed(1)}%`
                        : "Not calibrated (LinearSVC margin omitted)"}
                    </p>
                  </div>
                ) : (
                  <p className="text-xs text-ink-muted">
                    {result.component_status.queue?.detail ?? "Queue prediction unavailable."}
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader
                title="Suggested Priority"
                description="Trained on low / medium / high only"
              />
              <CardContent className="pt-0">
                {result.predicted_priority ? (
                  <div className="space-y-2">
                    <Badge
                      variant={ticketPriorityBadgeVariant(
                        result.predicted_priority.predicted_priority,
                      )}
                      className="text-xs"
                    >
                      {formatLabel(result.predicted_priority.predicted_priority)}
                    </Badge>
                    <p className="font-mono text-[11px] text-ink-muted">
                      {result.predicted_priority.model_name}
                    </p>
                    <p className="text-[11px] text-ink-subtle">
                      Confidence:{" "}
                      {result.predicted_priority.confidence !== null
                        ? `${(result.predicted_priority.confidence * 100).toFixed(1)}%`
                        : "Not calibrated (no urgent class in model)"}
                    </p>
                  </div>
                ) : (
                  <p className="text-xs text-ink-muted">
                    {result.component_status.priority?.detail ?? "Priority prediction unavailable."}
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader
                title="Predicted Sentiment"
                description="Pretrained DistilBERT (softmax probabilities)"
              />
              <CardContent className="pt-0">
                {result.predicted_sentiment ? (
                  <div className="space-y-2">
                    <Badge
                      variant={
                        result.predicted_sentiment.predicted_sentiment === "negative"
                          ? "danger"
                          : result.predicted_sentiment.predicted_sentiment === "positive"
                            ? "success"
                            : "neutral"
                      }
                    >
                      {formatLabel(result.predicted_sentiment.predicted_sentiment)}
                    </Badge>
                    <div className="space-y-1.5 pt-1">
                      {(["negative", "neutral", "positive"] as const).map((label) => {
                        const prob =
                          result.predicted_sentiment!.probabilities[label] ?? 0;
                        const color =
                          label === "negative"
                            ? "#e11d48"
                            : label === "positive"
                              ? "#0d9488"
                              : "#64748b";
                        return (
                          <div key={label} className="space-y-0.5">
                            <div className="flex justify-between text-[11px]">
                              <span className="text-ink-secondary">
                                {formatLabel(label)}
                              </span>
                              <span className="font-mono font-medium text-ink tabular-nums">
                                {(prob * 100).toFixed(1)}%
                              </span>
                            </div>
                            <SvgProgressBar
                              percentage={prob * 100}
                              color={color}
                              label={`${label} sentiment probability`}
                            />
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-ink-muted">
                    {result.component_status.sentiment?.detail ?? "Sentiment prediction unavailable."}
                  </p>
                )}
              </CardContent>
            </Card>
          </div>

          {/* Manual Override & Explicit Apply (Only when editing permitted) */}
          {selectedTicket && (
            <Card>
              <CardHeader
                title={`Manual Classification Override — Ticket #${selectedTicket.id}`}
                description="AI never mutates tickets automatically. Confirm or adjust suggestions before applying. Ticket status is never modified."
              />
              <CardContent className="pt-0">
                {canApplyOverride ? (
                  <div className="space-y-3">
                    {overrideError && (
                      <p role="alert" className="text-xs font-medium text-danger">
                        {overrideError}
                      </p>
                    )}
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 sm:items-end">
                      <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                        <span>Queue Override</span>
                        <input
                          type="text"
                          list="override-queue-options"
                          value={overrideQueue}
                          onChange={(event) => setOverrideQueue(event.target.value)}
                          placeholder="e.g., Technical Support"
                          className="h-9.5 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none"
                        />
                        <datalist id="override-queue-options">
                          {COMMON_QUEUE_SUGGESTIONS.map((q) => (
                            <option key={q} value={q} />
                          ))}
                        </datalist>
                      </label>

                      <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                        <span>Priority Override</span>
                        <select
                          value={overridePriority}
                          onChange={(event) =>
                            setOverridePriority(
                              event.target.value as TicketPriority | "",
                            )
                          }
                          className="h-9.5 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none"
                        >
                          <option value="">Unset</option>
                          {TICKET_PRIORITY_OPTIONS.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                      </label>

                      <Button
                        size="sm"
                        isLoading={applyingOverride}
                        onClick={() => void handleApplyOverride()}
                        leftIcon={<Check className="h-3.5 w-3.5" />}
                        className="h-9.5"
                      >
                        Apply Classification
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-start gap-2 rounded-lg border border-line bg-surface-subtle/70 px-3.5 py-2.5 text-xs text-ink-secondary">
                    <Info className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
                    <span>
                      Read-only: only an administrator or the assigned agent can
                      apply classification overrides to ticket #{selectedTicket.id}.
                    </span>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          {/* Grounded RAG Recommendation */}
          <Card>
            <CardHeader
              title="AI Resolution Recommendation (RAG)"
              description="AI-suggested guidance — clearly separated from confirmed historical resolutions."
              action={
                <Badge
                  variant={statusVariant(
                    result.component_status.rag?.status ?? "unavailable",
                  )}
                  dot
                >
                  {formatLabel(result.component_status.rag?.status ?? "unavailable")}
                </Badge>
              }
            />
            <CardContent className="space-y-4 pt-0">
              {result.generated_answer ? (
                <div
                  className={
                    result.component_status.rag?.status === "insufficient_context"
                      ? "rounded-lg border border-amber-200 bg-warning-soft/60 p-4 text-sm text-amber-950"
                      : "rounded-lg border border-line bg-canvas/60 p-4 text-sm leading-relaxed whitespace-pre-wrap text-ink"
                  }
                >
                  {result.generated_answer}
                </div>
              ) : (
                <p className="text-xs text-ink-muted">
                  {result.component_status.rag?.detail ??
                    "Grounded recommendation unavailable."}
                </p>
              )}

              {result.retrieved_sources.length > 0 && (
                <div className="space-y-2">
                  <p className="text-[11px] font-semibold tracking-[0.05em] text-ink-muted uppercase">
                    Knowledge Base Source Citations ({result.retrieved_sources.length})
                  </p>
                  {result.retrieved_sources.map((src, idx) => (
                    <div
                      key={`${src.source_type}-${src.source_id ?? "na"}-${idx}`}
                      className="rounded-lg border border-line bg-surface p-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="inline-flex items-center gap-1 rounded bg-accent-soft px-2 py-0.5 font-mono text-[11px] font-semibold text-accent-strong">
                            <BookOpen className="h-3 w-3" aria-hidden="true" />
                            Source {idx + 1}
                          </span>
                          <Badge variant="neutral">{formatLabel(src.source_type)}</Badge>
                          {src.source_id !== null && (
                            <span className="font-mono text-[11px] text-ink-muted">
                              #{src.source_id}
                            </span>
                          )}
                        </div>
                        <span className="font-mono text-[11px] font-semibold text-ink tabular-nums">
                          {src.similarity_score.toFixed(4)}
                        </span>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-ink-secondary">
                        {src.excerpt}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Similar Historical Tickets + Related Incidents */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader
                title="Similar Historical Tickets"
                description="Training-split records retrieved by cosine similarity."
              />
              <CardContent className="space-y-2.5 pt-0">
                {result.similar_tickets && result.similar_tickets.length > 0 ? (
                  result.similar_tickets.map((item) => (
                    <div
                      key={item.record_id}
                      className="rounded-lg border border-line bg-canvas/50 p-3"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-xs font-semibold text-ink">
                          {item.subject ?? `Record #${item.record_id}`}
                        </p>
                        <span className="shrink-0 font-mono text-[11px] font-semibold text-accent tabular-nums">
                          {item.similarity_score.toFixed(3)}
                        </span>
                      </div>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {item.queue && <Badge variant="neutral">{item.queue}</Badge>}
                        {item.priority && (
                          <Badge variant={ticketPriorityBadgeVariant(item.priority)}>
                            {formatLabel(item.priority)}
                          </Badge>
                        )}
                        {item.language && (
                          <Badge variant="neutral">{item.language.toUpperCase()}</Badge>
                        )}
                      </div>
                      {item.resolution && (
                        <div className="mt-2 rounded border border-teal-200 bg-success-soft/50 p-2 text-[11.5px] text-teal-900">
                          <span className="font-semibold">Historical resolution: </span>
                          {item.resolution}
                        </div>
                      )}
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-ink-muted">
                    {result.component_status.similar_tickets?.detail ??
                      "No similar historical tickets found."}
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader
                title="Related Existing Incidents"
                description="Read-only lookup from retrieved RAG incident sources."
              />
              <CardContent className="space-y-2.5 pt-0">
                {result.related_incidents && result.related_incidents.length > 0 ? (
                  result.related_incidents.map((inc) => (
                    <div
                      key={inc.incident_id}
                      className="rounded-lg border border-line bg-canvas/50 p-3"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-xs font-semibold text-ink">
                          #{inc.incident_id} — {inc.title}
                        </p>
                        <span className="shrink-0 font-mono text-[11px] font-semibold text-ink tabular-nums">
                          {inc.similarity_score.toFixed(3)}
                        </span>
                      </div>
                      <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                        <Badge variant="info" dot>
                          {formatLabel(inc.status)}
                        </Badge>
                        {inc.severity && (
                          <Badge variant="warning">{formatLabel(inc.severity)}</Badge>
                        )}
                        <CheckCircle2 className="h-3.5 w-3.5 text-teal-600" aria-hidden="true" />
                      </div>
                    </div>
                  ))
                ) : (
                  <p className="text-xs text-ink-muted">
                    {result.component_status.related_incidents?.detail ??
                      "No related incidents found."}
                  </p>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
