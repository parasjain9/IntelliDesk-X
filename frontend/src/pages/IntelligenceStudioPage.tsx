import {
  Activity,
  AlertCircle,
  BarChart3,
  Cpu,
  Layers,
  Lock,
  RefreshCw,
  Sparkles,
  Users,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { intelligenceApi } from "@/api/intelligenceApi";
import { SvgProgressBar } from "@/components/dashboard/SvgProgressBar";
import { CustomerIntelligencePanel } from "@/components/intelligence/CustomerIntelligencePanel";
import { IncidentDiscoveryPanel } from "@/components/intelligence/IncidentDiscoveryPanel";
import { TicketIntelligencePanel } from "@/components/intelligence/TicketIntelligencePanel";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/hooks/useAuth";
import type { ApiError } from "@/types/api";
import type { IntelligenceOverviewResponse } from "@/types/intelligence";
import { formatLabel } from "@/utils/formatters";

type StudioTab = "overview" | "ticket" | "customers" | "discovery";

export function IntelligenceStudioPage() {
  const { user } = useAuth();
  const isCustomer = user?.role === "customer";
  const isAdmin = user?.role === "admin";

  const [activeTab, setActiveTab] = useState<StudioTab>("overview");
  const [overview, setOverview] = useState<IntelligenceOverviewResponse | null>(
    null,
  );
  const [loading, setLoading] = useState(!isCustomer);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const fetchOverview = useCallback(async () => {
    if (isCustomer) return;
    setLoading(true);
    setErrorMessage(null);
    try {
      const data = await intelligenceApi.overview();
      setOverview(data);
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Unable to load AI intelligence overview.",
      );
    } finally {
      setLoading(false);
    }
  }, [isCustomer]);

  useEffect(() => {
    if (isCustomer) return;
    void fetchOverview();
  }, [isCustomer, fetchOverview]);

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
            AI predictions, similar-ticket retrieval, customer intelligence, and
            incident discovery are internal support operations tools.
          </p>
        </CardContent>
      </Card>
    );
  }

  const readyModels = overview
    ? overview.models.filter((item) => item.available).length
    : 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-[22px] font-semibold tracking-[-0.025em] text-ink">
              AI Support &amp; Customer Intelligence
            </h2>
            {overview && (
              <Badge variant={readyModels === overview.models.length ? "success" : "warning"} dot>
                {readyModels}/{overview.models.length} capabilities ready
              </Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            Monitor ML model readiness, analyze tickets with grounded RAG, explore
            customer insights, and run admin-triggered DBSCAN discovery.
          </p>
        </div>

        <Button
          variant="secondary"
          size="sm"
          onClick={() => void fetchOverview()}
          disabled={loading}
          leftIcon={
            <RefreshCw className={loading ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} />
          }
        >
          Refresh
        </Button>
      </div>

      {/* Tabs */}
      <div
        role="tablist"
        aria-label="Intelligence studio views"
        className="flex flex-wrap gap-1 rounded-xl border border-line bg-surface p-1 shadow-xs"
      >
        {(
          [
            { id: "overview", label: "Overview & Models", icon: Cpu },
            { id: "ticket", label: "Ticket Intelligence", icon: Sparkles },
            { id: "customers", label: "Customer Intelligence", icon: Users },
            { id: "discovery", label: "Incident Discovery", icon: Layers },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setActiveTab(tab.id)}
              className={
                active
                  ? "inline-flex cursor-pointer items-center gap-2 rounded-lg bg-accent px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition-colors"
                  : "inline-flex cursor-pointer items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium text-ink-secondary transition-colors hover:bg-surface-subtle hover:text-ink"
              }
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Error / Loading for overview-dependent tabs */}
      {errorMessage && activeTab !== "ticket" ? (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-danger-soft px-4 py-3 text-xs text-rose-800"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
          <Button variant="secondary" size="sm" onClick={() => void fetchOverview()}>
            Retry
          </Button>
        </div>
      ) : loading && !overview && activeTab !== "ticket" ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3" aria-label="Loading intelligence overview">
          {Array.from({ length: 6 }).map((_, idx) => (
            <Skeleton key={idx} className="h-28 w-full rounded-xl" />
          ))}
        </div>
      ) : null}

      {/* Tab: Overview & Models */}
      {activeTab === "overview" && overview && (
        <div className="space-y-5">
          {/* Model availability matrix */}
          <section aria-label="AI model availability">
            <h3 className="mb-3 text-xs font-semibold tracking-[0.06em] text-ink-muted uppercase">
              Model &amp; Capability Readiness
            </h3>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
              {overview.models.map((model) => (
                <Card key={model.key}>
                  <CardContent className="space-y-2.5 p-4">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-ink">
                          {model.name}
                        </p>
                        <p className="text-xs text-ink-muted">{model.task}</p>
                      </div>
                      <Badge variant={model.available ? "success" : "warning"} dot>
                        {model.available ? "Ready" : "Unavailable"}
                      </Badge>
                    </div>
                    <p className="truncate rounded bg-canvas/80 px-2 py-1 font-mono text-[11px] text-ink-secondary">
                      {model.model_name}
                    </p>
                    <p className="text-[11.5px] text-ink-secondary">
                      {model.status_detail}
                    </p>
                    {model.notes && (
                      <p className="text-[11px] leading-relaxed text-ink-subtle">
                        {model.notes}
                      </p>
                    )}
                  </CardContent>
                </Card>
              ))}
            </div>
          </section>

          {/* Classification & Sentiment Breakdowns */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            {[
              {
                title: "Tickets by Queue",
                items: overview.tickets.by_queue,
                color: "#4f46e5",
              },
              {
                title: "Tickets by Priority",
                items: overview.tickets.by_priority,
                color: "#d97706",
              },
              {
                title: "Tickets by Sentiment",
                items: overview.tickets.by_sentiment,
                color: "#0d9488",
              },
            ].map((section) => (
              <Card key={section.title}>
                <CardHeader title={section.title} />
                <CardContent className="space-y-3 pt-0">
                  {section.items.length === 0 ? (
                    <p className="text-xs text-ink-muted">No tickets recorded yet.</p>
                  ) : (
                    section.items.slice(0, 6).map((item) => {
                      const pct =
                        overview.tickets.total > 0
                          ? (item.count / overview.tickets.total) * 100
                          : 0;
                      return (
                        <div key={item.label} className="space-y-1">
                          <div className="flex items-center justify-between text-xs">
                            <span className="truncate pr-2 text-ink-secondary">
                              {formatLabel(item.label)}
                            </span>
                            <span className="font-mono text-[11px] font-semibold text-ink tabular-nums">
                              {item.count}
                            </span>
                          </div>
                          <SvgProgressBar
                            percentage={pct}
                            color={section.color}
                            label={`${item.label}: ${item.count}`}
                          />
                        </div>
                      );
                    })
                  )}
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Knowledge index + Honest Telemetry Unavailable Card */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader
                title="Knowledge Retrieval Index"
                description="Indexed documents and pgvector chunks backing RAG recommendations."
              />
              <CardContent className="space-y-3 pt-0">
                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-lg border border-line bg-canvas/60 p-3">
                    <p className="text-[11px] text-ink-muted">Documents</p>
                    <p className="mt-1 text-xl font-semibold text-ink tabular-nums">
                      {overview.knowledge.total_documents}
                    </p>
                  </div>
                  <div className="rounded-lg border border-line bg-canvas/60 p-3">
                    <p className="text-[11px] text-ink-muted">Vector Chunks</p>
                    <p className="mt-1 text-xl font-semibold text-ink tabular-nums">
                      {overview.knowledge.total_chunks}
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {overview.knowledge.by_source_type.map((src) => (
                    <Badge key={src.label} variant="neutral">
                      {formatLabel(src.label)}: {src.count}
                    </Badge>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader
                title="AI & Retrieval Telemetry"
                action={
                  <Badge variant="neutral">
                    {overview.retrieval_telemetry_available
                      ? "Active"
                      : "Unavailable"}
                  </Badge>
                }
              />
              <CardContent className="pt-0">
                <div className="flex items-start gap-3 rounded-lg border border-dashed border-line bg-canvas/60 p-4">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-surface-subtle text-ink-muted">
                    <BarChart3 className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div>
                    <p className="text-xs font-semibold text-ink">
                      Query telemetry not persisted yet
                    </p>
                    <p className="mt-1 text-[11.5px] leading-relaxed text-ink-muted">
                      Request volume, latency histograms, and acceptance rates are
                      not stored in PostgreSQL today. No estimated or fabricated AI
                      activity numbers are displayed.
                    </p>
                    <div className="mt-2 inline-flex items-center gap-1.5 text-[11px] text-ink-subtle">
                      <Activity className="h-3 w-3" aria-hidden="true" />
                      Requires a backend telemetry table + logging hook
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* Tab: Ticket Intelligence */}
      {activeTab === "ticket" && <TicketIntelligencePanel currentUser={user} />}

      {/* Tab: Customer Intelligence */}
      {activeTab === "customers" && overview && (
        <CustomerIntelligencePanel overview={overview} />
      )}

      {/* Tab: Incident Discovery */}
      {activeTab === "discovery" && overview && (
        <IncidentDiscoveryPanel
          isAdmin={isAdmin}
          overview={overview}
          onDiscoveryCompleted={() => void fetchOverview()}
        />
      )}
    </div>
  );
}
