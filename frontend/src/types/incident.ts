import type { TicketResponse } from "@/types/ticket";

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

export interface IncidentDetailResponse extends IncidentResponse {
  tickets: TicketResponse[];
}

export interface IncidentCreateRequest {
  title: string;
  description?: string | null;
  status?: IncidentStatus;
  severity?: IncidentSeverity | null;
  cluster_label?: number | null;
  first_seen_at?: string | null;
  last_seen_at?: string | null;
}

export interface IncidentUpdateRequest {
  title?: string;
  description?: string | null;
  status?: IncidentStatus;
  severity?: IncidentSeverity | null;
  cluster_label?: number | null;
  first_seen_at?: string;
  last_seen_at?: string;
}

export interface IncidentSeverityBreakdown {
  low: number;
  medium: number;
  high: number;
  critical: number;
  unset: number;
}

export interface IncidentSummaryResponse {
  total: number;
  open: number;
  investigating: number;
  resolved: number;
  closed: number;
  by_severity: IncidentSeverityBreakdown;
}
