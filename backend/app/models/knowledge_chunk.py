from datetime import datetime, timezone
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

KNOWLEDGE_SOURCE_TYPES = ("ticket_resolution", "incident", "knowledge_document")
EMBEDDING_DIMENSION = 384


def _utcnow() -> datetime:
    """Return the current UTC timestamp (timezone-aware)."""
    return datetime.now(timezone.utc)


class KnowledgeChunk(Base):
    """Stores chunked knowledge text and its 384-d pgvector embedding."""

    __tablename__ = "knowledge_chunks"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('ticket_resolution', 'incident', 'knowledge_document')",
            name="ck_knowledge_chunks_source_type",
        ),
        UniqueConstraint(
            "source_type",
            "source_id",
            "chunk_index",
            name="uq_knowledge_chunks_source_chunk",
        ),
        Index(
            "ix_knowledge_chunks_source_lookup",
            "source_type",
            "source_id",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(EMBEDDING_DIMENSION),
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        index=True,
    )
    source_id: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    # Mapped to DB column "metadata" because Base.metadata is reserved by SQLAlchemy.
    chunk_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSON,
        nullable=False,
        default=dict,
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
            f"<KnowledgeChunk id={self.id!r} source_type={self.source_type!r} "
            f"source_id={self.source_id!r} chunk_index={self.chunk_index!r}>"
        )
