from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

NotificationCategory = Literal["ticket", "incident", "system"]
NotificationEntityType = Literal["ticket", "incident"]


class NotificationResponse(BaseModel):
    """User-scoped in-app notification item."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    recipient_id: int
    actor_id: int | None = None
    category: NotificationCategory
    event_type: str
    title: str
    message: str
    entity_type: NotificationEntityType | None = None
    entity_id: int | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class UnreadCountResponse(BaseModel):
    """Unread notification count for the authenticated user."""

    unread_count: int = Field(..., ge=0)


class MarkAllReadResponse(BaseModel):
    """Result returned when marking all notifications as read."""

    updated_count: int = Field(..., ge=0)


class ActivityLogResponse(BaseModel):
    """Audit/activity log record (no emails or private customer details)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None = None
    actor_role: str | None = None
    category: NotificationCategory
    action: str
    summary: str
    entity_type: NotificationEntityType | None = None
    entity_id: int | None = None
    event_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
