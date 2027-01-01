export type TicketStatus = "open" | "in_progress" | "resolved" | "closed";
export type TicketPriority = "low" | "medium" | "high" | "urgent";

export interface TicketResponse {
  id: number;
  subject: string;
  description: string;
  status: TicketStatus;
  priority: TicketPriority | null;
  queue: string | null;
  language: string | null;
  sentiment: string | null;
  resolution: string | null;
  created_by_id: number | null;
  assigned_to_id: number | null;
  incident_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface TicketCreateRequest {
  subject: string;
  description: string;
  status?: TicketStatus;
  priority?: TicketPriority | null;
  queue?: string | null;
  language?: string | null;
}

export interface TicketUpdateRequest {
  subject?: string;
  description?: string;
  status?: TicketStatus;
  priority?: TicketPriority | null;
  queue?: string | null;
  language?: string | null;
  resolution?: string | null;
}

export interface TicketSummaryResponse {
  total: number;
  open: number;
  in_progress: number;
  resolved: number;
  closed: number;
}
