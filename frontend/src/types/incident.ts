export type IncidentStatus = "open" | "investigating" | "resolved" | "closed";
export type IncidentSeverity = "low" | "medium" | "high" | "critical";

export interface IncidentResponse {
  id: number;
  title: string;
  description: string | null;
  status: IncidentStatus;
  severity: IncidentSeverity | null;
  cluster_label: number | null;
  first_seen_at: string;
  last_seen_at: string;
  created_at: string;
  updated_at: string;
}
