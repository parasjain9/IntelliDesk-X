from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

KnowledgeDocumentStatus = Literal["queued", "processing", "completed", "failed"]
KnowledgeDocumentContentType = Literal["text/plain", "text/markdown"]
KnowledgeDocumentSort = Literal["newest", "oldest", "title", "size"]
KnowledgeSourceType = Literal["ticket_resolution", "incident", "knowledge_document"]
KnowledgeSyncSource = Literal["ticket_resolution", "incident"]

MAX_DOCUMENT_BYTES = 1_048_576  # 1 MiB
SUPPORTED_EXTENSIONS = (".txt", ".md")


def _strip_required(value: object, field_name: str) -> str:
    if value is None:
        raise ValueError(f"{field_name} cannot be null.")
    if not isinstance(value, str):
        return value  # type: ignore[return-value]
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty or whitespace.")
    return cleaned


class KnowledgeDocumentCreate(BaseModel):
    """Upload payload for UTF-8 plain text or Markdown knowledge documents."""

    title: str = Field(..., min_length=1, max_length=255)
    filename: str = Field(..., min_length=1, max_length=255)
    content_type: KnowledgeDocumentContentType
    content: str = Field(..., min_length=1)

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        return _strip_required(value, "title")

    @field_validator("filename", mode="before")
    @classmethod
    def validate_filename(cls, value: object) -> str:
        return _strip_required(value, "filename")

    @field_validator("content", mode="before")
    @classmethod
    def validate_content(cls, value: object) -> str:
        return _strip_required(value, "content")


class KnowledgeChunkPreview(BaseModel):
    """Stored chunk preview shown in the document detail drawer."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    chunk_index: int
    content: str
    created_at: datetime


class KnowledgeDocumentResponse(BaseModel):
    """Summary metadata for a knowledge base document (omits full raw body)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    filename: str
    content_type: KnowledgeDocumentContentType
    file_size_bytes: int
    status: KnowledgeDocumentStatus
    error_message: str | None = None
    chunk_count: int
    uploaded_by_id: int | None = None
    created_at: datetime
    updated_at: datetime


class KnowledgeDocumentDetailResponse(KnowledgeDocumentResponse):
    """Full document record with indexed chunks."""

    content: str
    chunks: list[KnowledgeChunkPreview] = Field(default_factory=list)


class KnowledgeChunkCounts(BaseModel):
    """Counts of stored pgvector chunks grouped by source type."""

    total: int
    knowledge_document: int
    ticket_resolution: int
    incident: int


class KnowledgeDocumentStatusCounts(BaseModel):
    """Counts of uploaded documents grouped by ingestion status."""

    total: int
    queued: int
    processing: int
    completed: int
    failed: int


class KnowledgeSummaryResponse(BaseModel):
    """Real database-backed overview metrics and runtime capability metadata."""

    documents: KnowledgeDocumentStatusCounts
    chunks: KnowledgeChunkCounts
    embedding_model: str
    embedding_dim: int
    llm_configured: bool
    max_file_size_bytes: int
    supported_extensions: list[str]


class KnowledgeSearchRequest(BaseModel):
    """Request schema for direct semantic vector search."""

    query: str = Field(..., min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=20)
    similarity_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    source_types: list[KnowledgeSourceType] | None = None

    @field_validator("query", mode="before")
    @classmethod
    def validate_query(cls, value: object) -> str:
        return _strip_required(value, "query")


class KnowledgeSearchResultItem(BaseModel):
    """Retrieved knowledge chunk entry returned by semantic vector search."""

    id: int
    source_type: str
    source_id: int | None = None
    chunk_index: int
    similarity_score: float = Field(..., ge=-1.0, le=1.0)
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class KnowledgeSearchResponse(BaseModel):
    """Structured vector search response."""

    query: str
    result_count: int = Field(..., ge=0)
    results: list[KnowledgeSearchResultItem] = Field(default_factory=list)


class KnowledgeSyncResponse(BaseModel):
    """Summary returned when syncing ticket resolutions or incidents into pgvector."""

    source_type: KnowledgeSyncSource
    records_scanned: int
    chunks_prepared: int
    chunks_inserted: int
    chunks_skipped_duplicate: int
    records_skipped_empty: int
