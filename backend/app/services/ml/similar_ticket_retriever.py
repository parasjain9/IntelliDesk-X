from dataclasses import dataclass
import json
from pathlib import Path
import re
import threading
from typing import Any

import numpy as np

from app.core.config import get_settings

DEFAULT_RETRIEVAL_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"


class RetrievalArtifactNotFoundError(Exception):
    """Raised when retrieval records or embedding files are missing."""


class RetrievalArtifactLoadError(Exception):
    """Raised when retrieval artifacts or embedding model fail to load/validate."""


class RetrievalError(Exception):
    """Raised when semantic retrieval fails unexpectedly."""


@dataclass(frozen=True)
class RetrievedTicket:
    """Single historical ticket returned by semantic similarity search."""

    record_id: int
    subject: str | None
    body: str | None
    similarity_score: float
    queue: str | None
    priority: str | None
    language: str | None
    resolution: str | None


@dataclass(frozen=True)
class SimilarTicketResult:
    """Structured result returned by the similar ticket retriever."""

    query: str
    results: list[RetrievedTicket]
    model_name: str
    top_k: int
    similarity_threshold: float


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _cosine_similarities(matrix: np.ndarray, query_vec: np.ndarray) -> np.ndarray:
    """Compute exact cosine similarity between each row in matrix and query_vec."""
    q = np.asarray(query_vec, dtype=np.float32).reshape(-1)
    if matrix.shape[1] != q.shape[0]:
        raise ValueError(
            f"Query embedding dimension ({q.shape[0]}) does not match "
            f"corpus dimension ({matrix.shape[1]})."
        )

    q_norm = float(np.linalg.norm(q))
    if q_norm == 0.0:
        return np.zeros(matrix.shape[0], dtype=np.float32)

    row_norms = np.linalg.norm(matrix, axis=1)
    denom = row_norms * q_norm
    dots = matrix @ q

    scores = np.zeros(matrix.shape[0], dtype=np.float32)
    valid = denom > 0.0
    scores[valid] = dots[valid] / denom[valid]
    return np.clip(scores, -1.0, 1.0)


class SimilarTicketRetrieverService:
    """Lazily loads historical ticket embeddings and Sentence Transformer model."""

    def __init__(
        self,
        records_path: Path,
        embeddings_path: Path,
        model_name: str = DEFAULT_RETRIEVAL_MODEL,
        default_threshold: float = 0.30,
        expected_dim: int | None = None,
    ) -> None:
        self.records_path = Path(records_path)
        self.embeddings_path = Path(embeddings_path)
        self.model_name = model_name
        self.default_threshold = default_threshold
        self.expected_dim = expected_dim
        self._records: list[dict[str, Any]] | None = None
        self._embeddings: np.ndarray | None = None
        self._model: Any | None = None
        self._load_lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        """Return True if records, embeddings, and encoder are all loaded."""
        return (
            self._records is not None
            and self._embeddings is not None
            and self._model is not None
        )

    def _load_resources(self) -> tuple[list[dict[str, Any]], np.ndarray, Any]:
        """Lazily load corpus records, embeddings, and embedding model once."""
        if (
            self._records is not None
            and self._embeddings is not None
            and self._model is not None
        ):
            return self._records, self._embeddings, self._model

        with self._load_lock:
            if (
                self._records is not None
                and self._embeddings is not None
                and self._model is not None
            ):
                return self._records, self._embeddings, self._model

            if not self.records_path.exists() or not self.records_path.is_file():
                raise RetrievalArtifactNotFoundError(
                    f"Retrieval records file not found: '{self.records_path.name}'."
                )
            if not self.embeddings_path.exists() or not self.embeddings_path.is_file():
                raise RetrievalArtifactNotFoundError(
                    f"Retrieval embeddings file not found: '{self.embeddings_path.name}'."
                )

            try:
                raw_records = json.loads(
                    self.records_path.read_text(encoding="utf-8")
                )
                embeddings = np.asarray(
                    np.load(self.embeddings_path, allow_pickle=False),
                    dtype=np.float32,
                )
            except Exception as exc:
                raise RetrievalArtifactLoadError(
                    "Failed to load retrieval corpus or embeddings."
                ) from exc

            if not isinstance(raw_records, list) or not raw_records:
                raise RetrievalArtifactLoadError(
                    "Retrieval records must be a non-empty JSON list."
                )
            if embeddings.ndim != 2 or embeddings.shape[0] == 0:
                raise RetrievalArtifactLoadError(
                    "Retrieval embeddings must be a non-empty 2D array."
                )
            if (
                self.expected_dim is not None
                and embeddings.shape[1] != self.expected_dim
            ):
                raise RetrievalArtifactLoadError(
                    f"Retrieval embedding dimension ({embeddings.shape[1]}) does not "
                    f"match expected dimension ({self.expected_dim})."
                )
            if embeddings.shape[0] != len(raw_records):
                raise RetrievalArtifactLoadError(
                    "Retrieval record count does not match embedding count."
                )
            if not np.isfinite(embeddings).all():
                raise RetrievalArtifactLoadError(
                    "Retrieval embeddings contain non-finite values."
                )

            seen_ids: set[int] = set()
            for record in raw_records:
                if not isinstance(record, dict) or "record_id" not in record:
                    raise RetrievalArtifactLoadError(
                        "Each retrieval record must be a dict containing 'record_id'."
                    )
                rec_id = int(record["record_id"])
                if rec_id in seen_ids:
                    raise RetrievalArtifactLoadError(
                        "Duplicate record_id detected in retrieval records."
                    )
                seen_ids.add(rec_id)

            try:
                from sentence_transformers import SentenceTransformer  # noqa: PLC0415

                model = SentenceTransformer(self.model_name)
            except Exception as exc:
                raise RetrievalArtifactLoadError(
                    "Failed to load sentence embedding model."
                ) from exc

            self._records = raw_records
            self._embeddings = embeddings
            self._model = model
            return raw_records, embeddings, model

    def retrieve(
        self,
        query: str,
        *,
        top_k: int = 5,
        similarity_threshold: float | None = None,
    ) -> SimilarTicketResult:
        """Retrieve top-k semantically similar historical tickets above threshold."""
        cleaned_query = _normalize_text(query)
        if not cleaned_query:
            raise ValueError("Query text cannot be empty or whitespace.")
        if top_k < 1:
            raise ValueError("top_k must be at least 1.")

        threshold = (
            self.default_threshold
            if similarity_threshold is None
            else similarity_threshold
        )
        if not (0.0 <= threshold <= 1.0):
            raise ValueError("similarity_threshold must be between 0.0 and 1.0.")

        records, embeddings, model = self._load_resources()

        try:
            encoded = model.encode(
                [cleaned_query],
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            query_vector = np.asarray(encoded, dtype=np.float32)[0]
            scores = _cosine_similarities(embeddings, query_vector)
        except Exception as exc:
            raise RetrievalError("Similar ticket retrieval failed.") from exc

        # Rank all indices by descending cosine similarity, then filter and slice.
        ranked_indices = np.argsort(scores)[::-1]
        matches: list[RetrievedTicket] = []
        for idx in ranked_indices:
            score = float(scores[idx])
            if score < threshold:
                break
            record = records[int(idx)]
            matches.append(
                RetrievedTicket(
                    record_id=int(record["record_id"]),
                    subject=record.get("subject"),
                    body=record.get("body"),
                    similarity_score=round(score, 4),
                    queue=record.get("queue"),
                    priority=record.get("priority"),
                    language=record.get("language"),
                    resolution=record.get("resolution"),
                )
            )
            if len(matches) >= top_k:
                break

        return SimilarTicketResult(
            query=cleaned_query,
            results=matches,
            model_name=self.model_name,
            top_k=top_k,
            similarity_threshold=threshold,
        )


_service_instance: SimilarTicketRetrieverService | None = None
_service_lock = threading.Lock()


def get_similar_ticket_retriever() -> SimilarTicketRetrieverService:
    """FastAPI dependency returning a cached SimilarTicketRetrieverService."""
    global _service_instance
    if _service_instance is not None:
        return _service_instance

    with _service_lock:
        if _service_instance is None:
            settings = get_settings()
            _service_instance = SimilarTicketRetrieverService(
                records_path=settings.resolved_retrieval_records_path,
                embeddings_path=settings.resolved_retrieval_embeddings_path,
                model_name=settings.retrieval_model_name,
                default_threshold=settings.retrieval_default_similarity_threshold,
                expected_dim=settings.rag_embedding_dim,
            )
    return _service_instance


def reset_similar_ticket_retriever() -> None:
    """Clear the cached service instance (useful for isolated tests)."""
    global _service_instance
    with _service_lock:
        _service_instance = None
