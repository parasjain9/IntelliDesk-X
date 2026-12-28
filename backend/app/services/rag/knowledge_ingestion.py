from dataclasses import dataclass
import re
import threading
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.incident import Incident
from app.models.knowledge_chunk import KNOWLEDGE_SOURCE_TYPES, KnowledgeChunk
from app.models.ticket import Ticket

_model_lock = threading.Lock()
_cached_models: dict[str, Any] = {}


class EmbeddingModelError(Exception):
    """Raised when the shared Sentence Transformer model cannot be loaded."""


@dataclass(frozen=True)
class PreparedChunk:
    """Intermediate chunk record prior to database persistence."""

    content: str
    embedding: list[float]
    source_type: str
    source_id: int | None
    chunk_index: int
    metadata: dict[str, Any]


@dataclass(frozen=True)
class IngestionSummary:
    """Summary metrics returned by a knowledge ingestion run."""

    source_type: str
    records_scanned: int
    chunks_prepared: int
    chunks_inserted: int
    chunks_skipped_duplicate: int
    records_skipped_empty: int


def _normalize_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def get_embedding_model(model_name: str | None = None) -> Any:
    """Lazily load and cache the Sentence Transformer model by name."""
    target_name = model_name or get_settings().rag_embedding_model_name
    cached = _cached_models.get(target_name)
    if cached is not None:
        return cached

    with _model_lock:
        cached = _cached_models.get(target_name)
        if cached is not None:
            return cached
        try:
            from sentence_transformers import SentenceTransformer  # noqa: PLC0415

            model = SentenceTransformer(target_name)
        except Exception as exc:
            raise EmbeddingModelError(
                f"Failed to load embedding model '{target_name}'."
            ) from exc

        _cached_models[target_name] = model
        return model


def reset_embedding_model_cache() -> None:
    """Clear cached embedding models (useful for isolated tests)."""
    with _model_lock:
        _cached_models.clear()


def chunk_text(
    text: str | None,
    *,
    max_chars: int = 800,
    overlap_chars: int = 100,
) -> list[str]:
    """Split normalized text into overlapping word-boundary chunks."""
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1.")
    if overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("overlap_chars must satisfy 0 <= overlap_chars < max_chars.")

    cleaned = _normalize_text(text)
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    total_len = len(cleaned)

    while start < total_len:
        end = min(start + max_chars, total_len)
        if end < total_len:
            # Prefer breaking on whitespace so words are not split arbitrarily.
            boundary = cleaned.rfind(" ", start, end)
            if boundary > start:
                end = boundary

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= total_len:
            break

        next_start = max(end - overlap_chars, start + 1)
        if next_start > 0 and cleaned[next_start - 1] != " ":
            next_space = cleaned.find(" ", next_start, end)
            if next_space != -1:
                next_start = next_space + 1
        start = next_start

    return chunks


def generate_embeddings(
    texts: list[str],
    *,
    model: Any | None = None,
    model_name: str | None = None,
    expected_dim: int | None = None,
    batch_size: int | None = None,
) -> np.ndarray:
    """Generate L2-normalized float32 embeddings of expected_dim in batches."""
    settings = get_settings()
    target_dim = expected_dim if expected_dim is not None else settings.rag_embedding_dim
    target_batch_size = (
        batch_size if batch_size is not None else settings.rag_ingestion_batch_size
    )

    if target_batch_size < 1:
        raise ValueError("batch_size must be at least 1.")
    if target_dim < 1:
        raise ValueError("expected_dim must be at least 1.")
    if not texts:
        return np.empty((0, target_dim), dtype=np.float32)

    encoder = model if model is not None else get_embedding_model(model_name)
    batches: list[np.ndarray] = []

    for offset in range(0, len(texts), target_batch_size):
        batch = texts[offset : offset + target_batch_size]
        encoded = encoder.encode(
            batch,
            batch_size=target_batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        arr = np.asarray(encoded, dtype=np.float32)
        if arr.ndim != 2 or arr.shape[0] != len(batch):
            raise ValueError(
                f"Unexpected embedding batch shape {arr.shape} for {len(batch)} texts."
            )
        if arr.shape[1] != target_dim:
            raise ValueError(
                f"Embedding dimension mismatch: expected {target_dim}, got {arr.shape[1]}."
            )
        if not np.isfinite(arr).all():
            raise ValueError("Generated embeddings contain non-finite values.")

        # Explicitly enforce unit L2 norm even if an encoder ignores normalize_embeddings.
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        safe_norms = np.where(norms > 0.0, norms, 1.0)
        batches.append(arr / safe_norms)

    return np.vstack(batches).astype(np.float32)


def persist_chunks(
    db: Session,
    chunks: list[PreparedChunk],
    *,
    batch_size: int | None = None,
) -> tuple[int, int]:
    """Persist chunks idempotently in batches. Returns (inserted, skipped_duplicates)."""
    if not chunks:
        return 0, 0

    settings = get_settings()
    target_batch_size = (
        batch_size if batch_size is not None else settings.rag_ingestion_batch_size
    )
    if target_batch_size < 1:
        raise ValueError("batch_size must be at least 1.")

    # Pre-load existing keys for the relevant source types/IDs to skip duplicates cleanly.
    keys = [
        (chunk.source_type, chunk.source_id, chunk.chunk_index) for chunk in chunks
    ]
    source_types = {k[0] for k in keys}
    existing_keys: set[tuple[str, int | None, int]] = set()
    statement = select(
        KnowledgeChunk.source_type,
        KnowledgeChunk.source_id,
        KnowledgeChunk.chunk_index,
    ).where(KnowledgeChunk.source_type.in_(source_types))
    for row in db.execute(statement).all():
        existing_keys.add((row[0], row[1], row[2]))

    seen_in_run: set[tuple[str, int | None, int]] = set()
    to_insert: list[KnowledgeChunk] = []
    skipped = 0

    for chunk in chunks:
        if chunk.source_type not in KNOWLEDGE_SOURCE_TYPES:
            raise ValueError(f"Unsupported source_type: '{chunk.source_type}'.")
        cleaned = _normalize_text(chunk.content)
        if not cleaned:
            raise ValueError("Cannot persist an empty knowledge chunk.")

        key = (chunk.source_type, chunk.source_id, chunk.chunk_index)
        if key in existing_keys or key in seen_in_run:
            skipped += 1
            continue
        seen_in_run.add(key)

        to_insert.append(
            KnowledgeChunk(
                content=cleaned,
                embedding=chunk.embedding,
                source_type=chunk.source_type,
                source_id=chunk.source_id,
                chunk_index=chunk.chunk_index,
                chunk_metadata=dict(chunk.metadata),
            )
        )

    if not to_insert:
        return 0, skipped

    try:
        for offset in range(0, len(to_insert), target_batch_size):
            db.add_all(to_insert[offset : offset + target_batch_size])
            db.flush()
        db.commit()
    except (IntegrityError, SQLAlchemyError):
        db.rollback()
        raise

    return len(to_insert), skipped


def ingest_ticket_resolutions(
    db: Session,
    *,
    model: Any | None = None,
    batch_size: int | None = None,
    max_chars: int = 800,
    overlap_chars: int = 100,
) -> IngestionSummary:
    """Ingest actual ticket resolutions (never user/auth data or invented answers)."""
    tickets = list(
        db.scalars(select(Ticket).order_by(Ticket.id.asc())).all()
    )
    raw_items: list[tuple[int, int, str, dict[str, Any]]] = []
    skipped_empty = 0

    for ticket in tickets:
        resolution = _normalize_text(ticket.resolution)
        if not resolution:
            skipped_empty += 1
            continue

        subject = _normalize_text(ticket.subject)
        full_text = (
            f"Subject: {subject}\nResolution: {resolution}"
            if subject
            else f"Resolution: {resolution}"
        )
        chunks = chunk_text(full_text, max_chars=max_chars, overlap_chars=overlap_chars)
        if not chunks:
            skipped_empty += 1
            continue

        # Explicitly exclude any user/authentication fields from chunk metadata.
        metadata: dict[str, Any] = {
            "ticket_id": ticket.id,
            "queue": ticket.queue,
            "priority": ticket.priority,
            "language": ticket.language,
            "status": ticket.status,
        }
        for idx, piece in enumerate(chunks):
            raw_items.append((ticket.id, idx, piece, metadata))

    if not raw_items:
        return IngestionSummary(
            source_type="ticket_resolution",
            records_scanned=len(tickets),
            chunks_prepared=0,
            chunks_inserted=0,
            chunks_skipped_duplicate=0,
            records_skipped_empty=skipped_empty,
        )

    embeddings = generate_embeddings(
        [item[2] for item in raw_items],
        model=model,
        batch_size=batch_size,
    )
    prepared = [
        PreparedChunk(
            content=content,
            embedding=embeddings[i].tolist(),
            source_type="ticket_resolution",
            source_id=ticket_id,
            chunk_index=chunk_index,
            metadata=metadata,
        )
        for i, (ticket_id, chunk_index, content, metadata) in enumerate(raw_items)
    ]
    inserted, skipped_dup = persist_chunks(db, prepared, batch_size=batch_size)

    return IngestionSummary(
        source_type="ticket_resolution",
        records_scanned=len(tickets),
        chunks_prepared=len(prepared),
        chunks_inserted=inserted,
        chunks_skipped_duplicate=skipped_dup,
        records_skipped_empty=skipped_empty,
    )


def ingest_incident_knowledge(
    db: Session,
    *,
    model: Any | None = None,
    batch_size: int | None = None,
    max_chars: int = 800,
    overlap_chars: int = 100,
) -> IngestionSummary:
    """Ingest incident titles and descriptions into the RAG knowledge store."""
    incidents = list(
        db.scalars(select(Incident).order_by(Incident.id.asc())).all()
    )
    raw_items: list[tuple[int, int, str, dict[str, Any]]] = []
    skipped_empty = 0

    for incident in incidents:
        title = _normalize_text(incident.title)
        description = _normalize_text(incident.description)
        if not title and not description:
            skipped_empty += 1
            continue

        parts = []
        if title:
            parts.append(f"Incident: {title}")
        if description:
            parts.append(f"Details: {description}")
        full_text = "\n".join(parts)

        chunks = chunk_text(full_text, max_chars=max_chars, overlap_chars=overlap_chars)
        if not chunks:
            skipped_empty += 1
            continue

        metadata: dict[str, Any] = {
            "incident_id": incident.id,
            "status": incident.status,
            "severity": incident.severity,
            "cluster_label": incident.cluster_label,
        }
        for idx, piece in enumerate(chunks):
            raw_items.append((incident.id, idx, piece, metadata))

    if not raw_items:
        return IngestionSummary(
            source_type="incident",
            records_scanned=len(incidents),
            chunks_prepared=0,
            chunks_inserted=0,
            chunks_skipped_duplicate=0,
            records_skipped_empty=skipped_empty,
        )

    embeddings = generate_embeddings(
        [item[2] for item in raw_items],
        model=model,
        batch_size=batch_size,
    )
    prepared = [
        PreparedChunk(
            content=content,
            embedding=embeddings[i].tolist(),
            source_type="incident",
            source_id=incident_id,
            chunk_index=chunk_index,
            metadata=metadata,
        )
        for i, (incident_id, chunk_index, content, metadata) in enumerate(raw_items)
    ]
    inserted, skipped_dup = persist_chunks(db, prepared, batch_size=batch_size)

    return IngestionSummary(
        source_type="incident",
        records_scanned=len(incidents),
        chunks_prepared=len(prepared),
        chunks_inserted=inserted,
        chunks_skipped_duplicate=skipped_dup,
        records_skipped_empty=skipped_empty,
    )
