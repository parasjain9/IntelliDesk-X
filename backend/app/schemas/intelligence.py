from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.prediction import (
    PriorityPredictionResponse,
    QueuePredictionResponse,
    SentimentPredictionResponse,
    SimilarTicketItem,
)

ComponentStatus = Literal["success", "failed", "unavailable", "insufficient_context"]


class IntelligenceRequest(BaseModel):
    """Request schema for unified support ticket intelligence analysis."""

    text: str = Field(..., min_length=1, max_length=20000)
    top_k: int = Field(default=5, ge=1, le=20)
    similarity_threshold: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("text", mode="before")
    @classmethod
    def validate_text(cls, value: object) -> object:
        if value is None:
            raise ValueError("text cannot be null.")
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("text cannot be empty or whitespace.")
        return cleaned


class ComponentResult(BaseModel):
    """Execution status and safe error metadata for one orchestrated component."""

    status: ComponentStatus
    error_category: str | None = None
    detail: str | None = None


class IntelligenceSource(BaseModel):
    """Retrieved RAG source reference preserved in the unified response."""

    source_type: str
    source_id: int | None = None
    similarity_score: float = Field(..., ge=-1.0, le=1.0)
    excerpt: str


class RelatedIncidentItem(BaseModel):
    """Summary of an existing incident semantically related to the ticket."""

    incident_id: int
    title: str
    status: str
    severity: str | None = None
    similarity_score: float = Field(..., ge=-1.0, le=1.0)


class IntelligenceResponse(BaseModel):
    """Unified analysis response coordinating all IntelliDesk X AI services."""

    query: str
    predicted_queue: QueuePredictionResponse | None = None
    predicted_priority: PriorityPredictionResponse | None = None
    predicted_sentiment: SentimentPredictionResponse | None = None
    similar_tickets: list[SimilarTicketItem] | None = None
    related_incidents: list[RelatedIncidentItem] | None = None
    generated_answer: str | None = None
    retrieved_sources: list[IntelligenceSource] = Field(default_factory=list)
    component_status: dict[str, ComponentResult]
    partial_failure: bool


class ModelAvailabilityItem(BaseModel):
    """Availability status of one AI/ML/RAG capability (never leaks paths or keys)."""

    key: str
    name: str
    task: str
    model_name: str
    available: bool
    confidence_supported: bool
    status_detail: str
    notes: str | None = None


class CountBreakdownItem(BaseModel):
    """Label/count pair returned by database aggregations."""

    label: str
    count: int


class CustomerVolumeItem(BaseModel):
    """Anonymized ticket history summary for a single customer ID."""

    customer_id: int | None
    total_tickets: int
    open_tickets: int
    resolved_tickets: int


class AgentWorkloadItem(BaseModel):
    """Ticket workload summary grouped by assigned agent ID."""

    agent_id: int | None
    assigned_tickets: int
    active_tickets: int
    resolved_tickets: int


class RecurringSubjectItem(BaseModel):
    """Repeated exact ticket subject observed in the database."""

    subject: str
    count: int


class TicketInsightsSummary(BaseModel):
    """Real PostgreSQL ticket aggregations powering AI & support insights."""

    total: int
    open: int
    in_progress: int
    resolved: int
    closed: int
    recent_7d_count: int
    unassigned_to_incident_count: int
    resolution_rate_pct: float
    by_queue: list[CountBreakdownItem]
    by_priority: list[CountBreakdownItem]
    by_sentiment: list[CountBreakdownItem]
    by_language: list[CountBreakdownItem]


class IncidentInsightsSummary(BaseModel):
    """Real PostgreSQL incident aggregations."""

    total: int
    open: int
    investigating: int
    resolved: int
    closed: int
    discovered_cluster_count: int


class KnowledgeInsightsSummary(BaseModel):
    """Real PostgreSQL vector store and document counts."""

    total_documents: int
    total_chunks: int
    by_source_type: list[CountBreakdownItem]


class CustomerIntelligenceSummary(BaseModel):
    """Aggregated customer issue history, repeat subjects, and agent workload."""

    top_customers: list[CustomerVolumeItem]
    agent_workload: list[AgentWorkloadItem]
    recurring_subjects: list[RecurringSubjectItem]


class IntelligenceOverviewResponse(BaseModel):
    """Read-only AI Intelligence overview backed solely by real DB & config state."""

    models: list[ModelAvailabilityItem]
    tickets: TicketInsightsSummary
    incidents: IncidentInsightsSummary
    knowledge: KnowledgeInsightsSummary
    customer_intelligence: CustomerIntelligenceSummary
    retrieval_telemetry_available: bool
    dataset_limitations: list[str]
