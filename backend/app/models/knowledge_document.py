from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

KNOWLEDGE_DOCUMENT_STATUSES = ("queued", "processing", "completed", "failed")
KNOWLEDGE_DOCUMENT_CONTENT_TYPES = ("text/plain", "text/markdown")

KnowledgeDocumentStatus = Literal["queued", "processing", "completed", "failed"]
KnowledgeDocumentContentType = Literal["text/plain", "text/markdown"]


def _utcnow() -> datetime:
    """Return the current UTC timestamp (timezone-aware)."""
    return datetime.now(timezone.utc)


class KnowledgeDocument(Base):
    """Stores uploaded text/markdown knowledge documents and ingestion status."""

    __tablename__ = "knowledge_documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'processing', 'completed', 'failed')",
            name="ck_knowledge_documents_status",
        ),
        CheckConstraint(
            "content_type IN ('text/plain', 'text/markdown')",
            name="ck_knowledge_documents_content_type",
        ),
        CheckConstraint(
            "file_size_bytes >= 0",
            name="ck_knowledge_documents_file_size",
        ),
        CheckConstraint(
            "chunk_count >= 0",
            name="ck_knowledge_documents_chunk_count",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(64), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="queued",
        server_default="queued",
        index=True,
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    chunk_count: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    uploaded_by_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
        server_default=func.now(),
    )

    def __repr__(self) -> str:
        return (
            f"<KnowledgeDocument id={self.id!r} filename={self.filename!r} "
            f"status={self.status!r}>"
        )
