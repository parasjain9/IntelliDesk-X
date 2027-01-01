export type ComponentStatus =
  | "success"
  | "failed"
  | "unavailable"
  | "insufficient_context";

export interface ComponentResult {
  status: ComponentStatus;
  error_category: string | null;
  detail: string | null;
}

export interface QueuePredictionResponse {
  predicted_queue: string;
  model_name: string;
  artifact_id: string;
  confidence: number | null;
}

export interface PriorityPredictionResponse {
  predicted_priority: "low" | "medium" | "high";
  model_name: string;
  artifact_id: string;
  confidence: number | null;
}

export interface SentimentPredictionResponse {
  predicted_sentiment: "positive" | "neutral" | "negative";
  probabilities: Record<"positive" | "neutral" | "negative", number>;
  model_name: string;
}

export interface SimilarTicketItem {
  record_id: number;
  subject: string | null;
  body: string | null;
  similarity_score: number;
  queue: string | null;
  priority: string | null;
  language: string | null;
  resolution: string | null;
}

export interface RelatedIncidentItem {
  incident_id: number;
  title: string;
  status: string;
  severity: string | null;
  similarity_score: number;
}

export interface IntelligenceSource {
  source_type: string;
  source_id: number | null;
  similarity_score: number;
  excerpt: string;
}

export interface IntelligenceRequest {
  text: string;
  top_k?: number;
  similarity_threshold?: number;
}

export interface IntelligenceResponse {
  query: string;
  predicted_queue: QueuePredictionResponse | null;
  predicted_priority: PriorityPredictionResponse | null;
  predicted_sentiment: SentimentPredictionResponse | null;
  similar_tickets: SimilarTicketItem[] | null;
  related_incidents: RelatedIncidentItem[] | null;
  generated_answer: string | null;
  retrieved_sources: IntelligenceSource[];
  component_status: Record<string, ComponentResult>;
  partial_failure: boolean;
}

export interface ModelAvailabilityItem {
  key: string;
  name: string;
  task: string;
  model_name: string;
  available: boolean;
  confidence_supported: boolean;
  status_detail: string;
  notes: string | null;
}

export interface CountBreakdownItem {
  label: string;
  count: number;
}

export interface CustomerVolumeItem {
  customer_id: number | null;
  total_tickets: number;
  open_tickets: number;
  resolved_tickets: number;
}

export interface AgentWorkloadItem {
  agent_id: number | null;
  assigned_tickets: number;
  active_tickets: number;
  resolved_tickets: number;
}

export interface RecurringSubjectItem {
  subject: string;
  count: number;
}

export interface IntelligenceOverviewResponse {
  models: ModelAvailabilityItem[];
  tickets: {
    total: number;
    open: number;
    in_progress: number;
    resolved: number;
    closed: number;
    recent_7d_count: number;
    unassigned_to_incident_count: number;
    resolution_rate_pct: number;
    by_queue: CountBreakdownItem[];
    by_priority: CountBreakdownItem[];
    by_sentiment: CountBreakdownItem[];
    by_language: CountBreakdownItem[];
  };
  incidents: {
    total: number;
    open: number;
    investigating: number;
    resolved: number;
    closed: number;
    discovered_cluster_count: number;
  };
  knowledge: {
    total_documents: number;
    total_chunks: number;
    by_source_type: CountBreakdownItem[];
  };
  customer_intelligence: {
    top_customers: CustomerVolumeItem[];
    agent_workload: AgentWorkloadItem[];
    recurring_subjects: RecurringSubjectItem[];
  };
  retrieval_telemetry_available: boolean;
  dataset_limitations: string[];
}

export interface IncidentDiscoveryRequest {
  eps: number;
  min_samples: number;
  min_cluster_size: number;
}

export interface DiscoveredIncidentSummary {
  incident_id: number;
  cluster_label: number;
  title: string;
  ticket_count: number;
  ticket_ids: number[];
}

export interface IncidentDiscoveryResponse {
  tickets_processed: number;
  clusters_discovered: number;
  incidents_created: number;
  noise_ticket_count: number;
  eps: number;
  min_samples: number;
  min_cluster_size: number;
  model_name: string;
  incidents: DiscoveredIncidentSummary[];
}
