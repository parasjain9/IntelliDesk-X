import {
  AlertCircle,
  Layers,
  Lock,
  Play,
} from "lucide-react";
import { useState, type FormEvent } from "react";

import { intelligenceApi } from "@/api/intelligenceApi";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";
import type {
  IncidentDiscoveryResponse,
  IntelligenceOverviewResponse,
} from "@/types/intelligence";

interface IncidentDiscoveryPanelProps {
  isAdmin: boolean;
  overview: IntelligenceOverviewResponse;
  onDiscoveryCompleted: () => void;
}

export function IncidentDiscoveryPanel({
  isAdmin,
  overview,
  onDiscoveryCompleted,
}: IncidentDiscoveryPanelProps) {
  const { showToast } = useToast();

  const [eps, setEps] = useState(0.25);
  const [minSamples, setMinSamples] = useState(5);
  const [minClusterSize, setMinClusterSize] = useState(5);
  const [running, setRunning] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [result, setResult] = useState<IncidentDiscoveryResponse | null>(null);

  async function handleRun(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!isAdmin) return;
    setErrorMessage(null);

    if (eps <= 0 || eps > 2) {
      setErrorMessage("eps must be greater than 0 and at most 2.0.");
      return;
    }
    if (minSamples < 2 || minSamples > 100) {
      setErrorMessage("min_samples must be between 2 and 100.");
      return;
    }
    if (minClusterSize < 2 || minClusterSize > 500) {
      setErrorMessage("min_cluster_size must be between 2 and 500.");
      return;
    }

    setRunning(true);
    setResult(null);
    try {
      const response = await intelligenceApi.discoverIncidents({
        eps,
        min_samples: minSamples,
        min_cluster_size: minClusterSize,
      });
      setResult(response);
      showToast({
        variant: response.incidents_created > 0 ? "success" : "info",
        title: "Incident discovery finished",
        description: `Created ${response.incidents_created} incident${response.incidents_created === 1 ? "" : "s"} from ${response.tickets_processed} eligible tickets.`,
      });
      onDiscoveryCompleted();
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Incident discovery failed. Please try again.",
      );
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-muted">
              Unassigned Tickets Eligible for Clustering
            </p>
            <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
              {overview.tickets.unassigned_to_incident_count}
            </p>
            <p className="mt-0.5 text-[11px] text-ink-subtle">
              Tickets with no linked incident_id
            </p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs font-medium text-ink-muted">
              Cluster-Discovered Incidents
            </p>
            <p className="mt-2 text-2xl font-semibold text-ink tabular-nums">
              {overview.incidents.discovered_cluster_count}
            </p>
            <p className="mt-0.5 text-[11px] text-ink-subtle">
              Existing incidents with a DBSCAN cluster label
            </p>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader
          title="Automated Incident Discovery (DBSCAN)"
          description="Clusters unassigned tickets using paraphrase-multilingual-MiniLM-L12-v2 cosine distance. Never runs automatically on page load."
        />
        <CardContent className="pt-0">
          {!isAdmin ? (
            <div className="flex items-start gap-2.5 rounded-lg border border-line bg-surface-subtle/70 px-4 py-3 text-xs text-ink-secondary">
              <Lock className="mt-0.5 h-4 w-4 shrink-0 text-ink-muted" aria-hidden="true" />
              <span>
                Administrator permission is required to trigger DBSCAN incident
                discovery (`POST /api/v1/incidents/discover`). Existing
                discovered incidents are visible in the Incidents workspace.
              </span>
            </div>
          ) : (
            <form onSubmit={handleRun} className="space-y-4">
              {errorMessage && (
                <div
                  role="alert"
                  className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs text-rose-800"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{errorMessage}</span>
                </div>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                  <span>eps (cosine distance)</span>
                  <input
                    type="number"
                    step="0.05"
                    min="0.05"
                    max="2"
                    value={eps}
                    onChange={(event) => setEps(Number(event.target.value))}
                    className="h-9.5 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </label>

                <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                  <span>min_samples</span>
                  <input
                    type="number"
                    min="2"
                    max="100"
                    value={minSamples}
                    onChange={(event) =>
                      setMinSamples(Number.parseInt(event.target.value, 10) || 2)
                    }
                    className="h-9.5 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </label>

                <label className="flex flex-col gap-1 text-xs font-medium text-ink">
                  <span>min_cluster_size</span>
                  <input
                    type="number"
                    min="2"
                    max="500"
                    value={minClusterSize}
                    onChange={(event) =>
                      setMinClusterSize(
                        Number.parseInt(event.target.value, 10) || 2,
                      )
                    }
                    className="h-9.5 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none"
                  />
                </label>
              </div>

              <div className="flex justify-end">
                <Button
                  type="submit"
                  size="sm"
                  isLoading={running}
                  leftIcon={<Play className="h-3.5 w-3.5" />}
                >
                  Run Incident Discovery
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>

      {result && (
        <Card>
          <CardHeader
            title="Discovery Run Results"
            description={`Embedding model: ${result.model_name} (eps=${result.eps}, min_samples=${result.min_samples}, min_cluster_size=${result.min_cluster_size})`}
          />
          <CardContent className="space-y-4 pt-0">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-lg border border-line bg-canvas/60 p-3">
                <p className="text-[11px] text-ink-muted">Tickets Processed</p>
                <p className="mt-1 text-lg font-semibold text-ink tabular-nums">
                  {result.tickets_processed}
                </p>
              </div>
              <div className="rounded-lg border border-line bg-canvas/60 p-3">
                <p className="text-[11px] text-ink-muted">Clusters Discovered</p>
                <p className="mt-1 text-lg font-semibold text-ink tabular-nums">
                  {result.clusters_discovered}
                </p>
              </div>
              <div className="rounded-lg border border-line bg-canvas/60 p-3">
                <p className="text-[11px] text-ink-muted">Incidents Created</p>
                <p className="mt-1 text-lg font-semibold text-teal-700 tabular-nums">
                  {result.incidents_created}
                </p>
              </div>
              <div className="rounded-lg border border-line bg-canvas/60 p-3">
                <p className="text-[11px] text-ink-muted">Noise / Unclustered</p>
                <p className="mt-1 text-lg font-semibold text-ink tabular-nums">
                  {result.noise_ticket_count}
                </p>
              </div>
            </div>

            {result.incidents.length === 0 ? (
              <p className="rounded-lg border border-dashed border-line bg-canvas/40 p-4 text-xs text-ink-muted">
                No qualifying clusters met min_cluster_size={result.min_cluster_size}.
                This is normal when fewer unassigned tickets exist or tickets are
                semantically unrelated.
              </p>
            ) : (
              <div className="space-y-2.5">
                {result.incidents.map((item) => (
                  <div
                    key={item.incident_id}
                    className="rounded-lg border border-line bg-surface p-3.5"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Layers className="h-4 w-4 text-accent" aria-hidden="true" />
                        <span className="text-xs font-semibold text-ink">
                          Incident #{item.incident_id}: {item.title}
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <Badge variant="accent">Cluster #{item.cluster_label}</Badge>
                        <Badge variant="success">{item.ticket_count} tickets</Badge>
                      </div>
                    </div>
                    <p className="mt-1.5 font-mono text-[11px] text-ink-muted">
                      Ticket IDs: {item.ticket_ids.map((id) => `#${id}`).join(", ")}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
