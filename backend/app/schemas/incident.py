from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.ticket import TicketResponse

IncidentStatus = Literal["open", "investigating", "resolved", "closed"]
IncidentSeverity = Literal["low", "medium", "high", "critical"]


def _strip_required_title(value: object) -> str:
    if value is None:
        raise ValueError("title cannot be null.")
    if not isinstance(value, str):
        return value  # type: ignore[return-value]
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("title cannot be empty or whitespace.")
    return cleaned


def _strip_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _validate_time_order(
    first_seen_at: datetime | None,
    last_seen_at: datetime | None,
) -> None:
    if first_seen_at is None or last_seen_at is None:
        return
    if (first_seen_at.tzinfo is None) != (last_seen_at.tzinfo is None):
        return
    if last_seen_at < first_seen_at:
        raise ValueError("last_seen_at cannot be earlier than first_seen_at.")


class IncidentCreate(BaseModel):
    """Request schema for creating a new incident."""

    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    status: IncidentStatus = "open"
    severity: IncidentSeverity | None = None
    cluster_label: int | None = None
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        return _strip_required_title(value)

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)

    @model_validator(mode="after")
    def validate_timestamps(self) -> "IncidentCreate":
        _validate_time_order(self.first_seen_at, self.last_seen_at)
        return self


class IncidentUpdate(BaseModel):
    """Request schema for partially updating an existing incident."""

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    status: IncidentStatus | None = None
    severity: IncidentSeverity | None = None
    cluster_label: int | None = None
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        return _strip_required_title(value)

    @field_validator("status", "first_seen_at", "last_seen_at", mode="before")
    @classmethod
    def reject_explicit_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Field cannot be null.")
        return value

    @field_validator("description")
    @classmethod
    def normalize_description(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)

    @model_validator(mode="after")
    def validate_timestamps(self) -> "IncidentUpdate":
        _validate_time_order(self.first_seen_at, self.last_seen_at)
        return self


class IncidentResponse(BaseModel):
    """Response schema representing an incident."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None = None
    status: IncidentStatus
    severity: IncidentSeverity | None = None
    cluster_label: int | None = None
    first_seen_at: datetime
    last_seen_at: datetime
    created_at: datetime
    updated_at: datetime


class IncidentDetailResponse(IncidentResponse):
    """Detailed incident response including its associated tickets."""

    tickets: list[TicketResponse] = Field(default_factory=list)


class IncidentSeverityBreakdown(BaseModel):
    """Counts of incidents grouped by severity level."""

    low: int
    medium: int
    high: int
    critical: int
    unset: int


class IncidentSummaryResponse(BaseModel):
    """Aggregate incident status and severity counts."""

    total: int
    open: int
    investigating: int
    resolved: int
    closed: int
    by_severity: IncidentSeverityBreakdown


class IncidentDiscoveryRequest(BaseModel):
    """Optional DBSCAN clustering parameters for automated incident discovery."""

    eps: float = Field(
        default=0.25,
        gt=0.0,
        le=2.0,
        description="Maximum cosine distance between neighboring tickets.",
    )
    min_samples: int = Field(
        default=5,
        ge=2,
        le=100,
        description="Minimum neighbors required by DBSCAN to form a core point.",
    )
    min_cluster_size: int = Field(
        default=5,
        ge=2,
        le=500,
        description="Minimum number of tickets required to create an incident.",
    )


class DiscoveredIncidentSummary(BaseModel):
    """Summary of a single incident created during automated discovery."""

    incident_id: int
    cluster_label: int
    title: str
    ticket_count: int = Field(..., ge=1)
    ticket_ids: list[int]


class IncidentDiscoveryResponse(BaseModel):
    """Structured summary returned by automated incident discovery."""

    tickets_processed: int = Field(..., ge=0)
    clusters_discovered: int = Field(..., ge=0)
    incidents_created: int = Field(..., ge=0)
    noise_ticket_count: int = Field(..., ge=0)
    eps: float
    min_samples: int
    min_cluster_size: int
    model_name: str
    incidents: list[DiscoveredIncidentSummary] = Field(default_factory=list)
