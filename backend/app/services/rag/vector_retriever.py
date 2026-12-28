from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.knowledge_chunk import KnowledgeChunk
from app.services.rag.knowledge_ingestion import generate_embeddings


@dataclass(frozen=True)
class RetrievedKnowledgeChunk:
    """Single knowledge chunk returned by semantic similarity search."""

    id: int
    content: str
    source_type: str
    source_id: int | None
    chunk_index: int
    similarity_score: float
    metadata: dict[str, Any]


def distance_to_similarity(cosine_distance: float) -> float:
    """Convert pgvector cosine distance [0, 2] to cosine similarity [-1, 1]."""
    similarity = 1.0 - float(cosine_distance)
    return round(max(-1.0, min(1.0, similarity)), 4)


def embed_query(
    query: str,
    *,
    model: Any | None = None,
    model_name: str | None = None,
    expected_dim: int | None = None,
) -> list[float]:
    """Normalize, embed, and L2-normalize a single search query."""
    cleaned = " ".join(query.split())
    if not cleaned:
        raise ValueError("Query text cannot be empty or whitespace.")

    matrix = generate_embeddings(
        [cleaned],
        model=model,
        model_name=model_name,
        expected_dim=expected_dim,
        batch_size=1,
    )
    return matrix[0].tolist()


def similarity_search(
    db: Session,
    query: str,
    *,
    top_k: int | None = None,
    similarity_threshold: float | None = None,
    source_types: list[str] | None = None,
    model: Any | None = None,
) -> list[RetrievedKnowledgeChunk]:
    """Search knowledge_chunks using PostgreSQL pgvector cosine distance.

    Converts cosine distance (0 = identical, 2 = opposite) into cosine
    similarity (1 - distance) and returns results ranked highest-first.
    """
    settings = get_settings()
    k = top_k if top_k is not None else settings.rag_default_top_k
    threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else settings.rag_default_similarity_threshold
    )

    if k < 1:
        raise ValueError("top_k must be at least 1.")
    if not (0.0 <= threshold <= 1.0):
        raise ValueError("similarity_threshold must be between 0.0 and 1.0.")

    query_embedding = embed_query(query, model=model)

    # In pgvector, cosine_distance = 1 - cosine_similarity.
    # Therefore similarity >= threshold is equivalent to distance <= 1 - threshold.
    max_distance = 1.0 - threshold
    distance_expr = KnowledgeChunk.embedding.cosine_distance(query_embedding)

    statement = select(KnowledgeChunk, distance_expr.label("cosine_distance"))
    if source_types:
        statement = statement.where(KnowledgeChunk.source_type.in_(source_types))

    statement = (
        statement.where(distance_expr <= max_distance)
        .order_by(distance_expr.asc())
        .limit(k)
    )

    rows = db.execute(statement).all()
    results: list[RetrievedKnowledgeChunk] = []
    for chunk, raw_distance in rows:
        results.append(
            RetrievedKnowledgeChunk(
                id=chunk.id,
                content=chunk.content,
                source_type=chunk.source_type,
                source_id=chunk.source_id,
                chunk_index=chunk.chunk_index,
                similarity_score=distance_to_similarity(float(raw_distance)),
                metadata=dict(chunk.chunk_metadata or {}),
            )
        )
    return results
