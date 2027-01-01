from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

NOTIFICATION_CATEGORIES = ("ticket", "incident", "system")
NOTIFICATION_ENTITY_TYPES = ("ticket", "incident")

NotificationCategory = Literal["ticket", "incident", "system"]


def _utcnow() -> datetime:
    """Return the current UTC timestamp (timezone-aware)."""
    return datetime.now(timezone.utc)


class Notification(Base):
    """User-scoped in-app notification record."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint(
            "category IN ('ticket', 'incident', 'system')",
            name="ck_notifications_category",
        ),
        CheckConstraint(
            "entity_type IS NULL OR entity_type IN ('ticket', 'incident')",
            name="ck_notifications_entity_type",
        ),
        Index(
            "ix_notifications_recipient_created",
            "recipient_id",
            "created_at",
        ),
        Index(
            "ix_notifications_recipient_unread",
            "recipient_id",
            "is_read",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recipient_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    category: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dedup_key: Mapped[str | None] = mapped_column(
        String(160),
        nullable=True,
        unique=True,
    )
    is_read: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
        index=True,
    )
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
        index=True,
    )

    def __repr__(self) -> str:
        return (
            f"<Notification id={self.id!r} recipient_id={self.recipient_id!r} "
            f"event_type={self.event_type!r} is_read={self.is_read!r}>"
        )
