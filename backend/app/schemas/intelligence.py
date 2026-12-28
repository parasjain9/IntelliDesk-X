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
