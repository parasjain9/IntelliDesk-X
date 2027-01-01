from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TicketStatus = Literal["open", "in_progress", "resolved", "closed"]
TicketPriority = Literal["low", "medium", "high", "urgent"]


def _strip_required_text(value: object, field_name: str) -> str:
    if value is None:
        raise ValueError(f"{field_name} cannot be null.")
    if not isinstance(value, str):
        return value  # type: ignore[return-value]
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty or whitespace.")
    return cleaned


def _strip_optional_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class TicketCreate(BaseModel):
    """Request schema for creating a new support ticket."""

    subject: str = Field(..., min_length=1, max_length=255)
    description: str = Field(..., min_length=1)
    status: TicketStatus = "open"
    priority: TicketPriority | None = None
    queue: str | None = Field(default=None, max_length=100)
    language: str | None = Field(default=None, max_length=20)

    @field_validator("subject", mode="before")
    @classmethod
    def validate_subject(cls, value: object) -> str:
        return _strip_required_text(value, "subject")

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return _strip_required_text(value, "description")

    @field_validator("queue", "language")
    @classmethod
    def normalize_optional_fields(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class TicketUpdate(BaseModel):
    """Request schema for partially updating an existing support ticket."""

    subject: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1)
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    queue: str | None = Field(default=None, max_length=100)
    language: str | None = Field(default=None, max_length=20)
    resolution: str | None = None

    @field_validator("subject", mode="before")
    @classmethod
    def validate_subject(cls, value: object) -> str:
        return _strip_required_text(value, "subject")

    @field_validator("description", mode="before")
    @classmethod
    def validate_description(cls, value: object) -> str:
        return _strip_required_text(value, "description")

    @field_validator("status", mode="before")
    @classmethod
    def validate_status_not_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("status cannot be null.")
        return value

    @field_validator("queue", "language", "resolution")
    @classmethod
    def normalize_optional_fields(cls, value: str | None) -> str | None:
        return _strip_optional_text(value)


class TicketResponse(BaseModel):
    """Response schema representing a support ticket (no sensitive user fields)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    subject: str
    description: str
    status: TicketStatus
    priority: TicketPriority | None = None
    queue: str | None = None
    language: str | None = None
    sentiment: str | None = None
    resolution: str | None = None
    created_by_id: int | None = None
    assigned_to_id: int | None = None
    incident_id: int | None = None
    created_at: datetime
    updated_at: datetime


class TicketSummaryResponse(BaseModel):
    """Aggregate status counts for tickets visible to the requesting user."""

    total: int
    open: int
    in_progress: int
    resolved: int
    closed: int


class TicketAssignRequest(BaseModel):
    """Admin request schema to assign, reassign, or unassign a support ticket."""

    assigned_to_id: int | None = Field(default=None, ge=1)
