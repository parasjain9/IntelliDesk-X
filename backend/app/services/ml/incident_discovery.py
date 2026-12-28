from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import re
import threading
from typing import Any

import numpy as np
from sklearn.cluster import DBSCAN
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.ticket import Ticket
from app.services import incident_service

DEFAULT_EMBEDDING_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_EPS = 0.25
DEFAULT_MIN_SAMPLES = 5
DEFAULT_MIN_CLUSTER_SIZE = 5
_TITLE_MAX_LENGTH = 255


class IncidentDiscoveryModelError(Exception):
    """Raised when the sentence embedding model cannot be loaded."""


class IncidentDiscoveryError(Exception):
    """Raised when automated incident discovery fails unexpectedly."""


@dataclass(frozen=True)
class DiscoveredIncidentInfo:
    """Summary of a single incident created from a DBSCAN cluster."""

    incident_id: int
    cluster_label: int
    title: str
    ticket_count: int
    ticket_ids: list[int]


@dataclass(frozen=True)
class IncidentDiscoveryResult:
    """Structured result of an automated incident discovery run."""

    tickets_processed: int
    clusters_discovered: int
    incidents_created: int
    noise_ticket_count: int
    eps: float
    min_samples: int
    min_cluster_size: int
    model_name: str
    incidents: list[DiscoveredIncidentInfo]


def _normalize_text(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def _build_ticket_text(ticket: Ticket) -> str:
    subject = _normalize_text(ticket.subject)
    description = _normalize_text(ticket.description)
    if subject and description:
        return f"{subject} {description}"
    return subject or description


def _build_cluster_title(tickets: list[Ticket], cluster_label: int) -> str:
    """Generate a concise descriptive title from the cluster's ticket subjects."""
    subjects = [_normalize_text(t.subject) for t in tickets if _normalize_text(t.subject)]
    if not subjects:
        return f"Discovered Incident Cluster {cluster_label}"

    most_common_subject, _ = Counter(subjects).most_common(1)[0]
    title = f"Recurring Issue: {most_common_subject}"
    if len(title) > _TITLE_MAX_LENGTH:
        return title[: _TITLE_MAX_LENGTH - 3].rstrip() + "..."
    return title


def _build_cluster_description(tickets: list[Ticket], cluster_label: int) -> str:
    """Build a summary description without mutating original ticket texts."""
    unique_subjects: list[str] = []
    for ticket in tickets:
        cleaned = _normalize_text(ticket.subject)
        if cleaned and cleaned not in unique_subjects:
            unique_subjects.append(cleaned)
        if len(unique_subjects) >= 3:
            break

    base = (
        f"Automatically grouped from {len(tickets)} unassigned tickets "
        f"(DBSCAN cluster {cluster_label})."
    )
    if unique_subjects:
        return f"{base} Sample subjects: {'; '.join(unique_subjects)}."
    return base


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _fetch_eligible_tickets(db: Session) -> list[Ticket]:
    """Fetch unassigned tickets not yet linked to any incident."""
    statement = (
        select(Ticket)
        .where(Ticket.incident_id.is_(None))
        .order_by(Ticket.id.asc())
    )
    return list(db.scalars(statement).all())


class IncidentDiscoveryService:
    """Clusters unassigned tickets into incidents using SentenceTransformer + DBSCAN."""

    def __init__(self, model_name: str = DEFAULT_EMBEDDING_MODEL) -> None:
        self.model_name = model_name
        self._model: Any | None = None
        self._load_lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def _load_model(self) -> Any:
        """Lazily import and load the Sentence Transformer model once."""
        if self._model is not None:
            return self._model

        with self._load_lock:
            if self._model is not None:
                return self._model

            try:
                from sentence_transformers import SentenceTransformer  # noqa: PLC0415

                model = SentenceTransformer(self.model_name)
            except Exception as exc:
                raise IncidentDiscoveryModelError(
                    "Failed to load sentence embedding model for incident discovery."
                ) from exc

            self._model = model
            return model

    def discover_incidents(
        self,
        db: Session,
        *,
        eps: float = DEFAULT_EPS,
        min_samples: int = DEFAULT_MIN_SAMPLES,
        min_cluster_size: int = DEFAULT_MIN_CLUSTER_SIZE,
    ) -> IncidentDiscoveryResult:
        """Discover clusters among unassigned tickets and create incident records."""
        if not (0.0 < eps <= 2.0):
            raise ValueError("eps must be greater than 0.0 and at most 2.0.")
        if min_samples < 2:
            raise ValueError("min_samples must be at least 2.")
        if min_cluster_size < 2:
            raise ValueError("min_cluster_size must be at least 2.")

        candidates = _fetch_eligible_tickets(db)
        eligible_tickets: list[Ticket] = []
        texts: list[str] = []
        for ticket in candidates:
            combined = _build_ticket_text(ticket)
            if combined:
                eligible_tickets.append(ticket)
                texts.append(combined)

        tickets_processed = len(eligible_tickets)
        if tickets_processed == 0 or tickets_processed < min_samples:
            return IncidentDiscoveryResult(
                tickets_processed=tickets_processed,
                clusters_discovered=0,
                incidents_created=0,
                noise_ticket_count=tickets_processed,
                eps=eps,
                min_samples=min_samples,
                min_cluster_size=min_cluster_size,
                model_name=self.model_name,
                incidents=[],
            )

        model = self._load_model()

        try:
            raw_embeddings = model.encode(
                texts,
                convert_to_numpy=True,
                normalize_embeddings=True,
            )
            embeddings = np.asarray(raw_embeddings, dtype=np.float32)
            if embeddings.ndim != 2 or embeddings.shape[0] != tickets_processed:
                raise ValueError("Embedding shape does not match eligible ticket count.")
            if not np.isfinite(embeddings).all():
                raise ValueError("Embeddings contain non-finite values.")

            labels = DBSCAN(
                eps=eps,
                min_samples=min_samples,
                metric="cosine",
            ).fit_predict(embeddings)
        except Exception as exc:
            raise IncidentDiscoveryError(
                "DBSCAN incident discovery failed during clustering."
            ) from exc

        clusters: dict[int, list[Ticket]] = defaultdict(list)
        noise_count = 0
        for ticket, raw_label in zip(eligible_tickets, labels):
            label = int(raw_label)
            if label == -1:
                noise_count += 1
            else:
                clusters[label].append(ticket)

        clusters_discovered = len(clusters)
        created_summaries: list[DiscoveredIncidentInfo] = []
        created_incidents_pending: list[tuple[Any, int, str, list[int]]] = []

        # Create all qualifying incidents and associate tickets in ONE transaction.
        try:
            for cluster_label in sorted(clusters):
                cluster_tickets = clusters[cluster_label]
                if len(cluster_tickets) < min_cluster_size:
                    noise_count += len(cluster_tickets)
                    continue

                timestamps = [
                    _as_utc(t.created_at)
                    for t in cluster_tickets
                    if t.created_at is not None
                ]
                now_utc = datetime.now(timezone.utc)
                first_seen = min(timestamps) if timestamps else now_utc
                last_seen = max(timestamps) if timestamps else now_utc

                title = _build_cluster_title(cluster_tickets, cluster_label)
                description = _build_cluster_description(
                    cluster_tickets, cluster_label
                )

                incident = incident_service.create_incident_for_tickets(
                    db,
                    title=title,
                    description=description,
                    cluster_label=cluster_label,
                    first_seen_at=first_seen,
                    last_seen_at=last_seen,
                    tickets=cluster_tickets,
                    commit=False,
                )
                created_incidents_pending.append(
                    (
                        incident,
                        cluster_label,
                        title,
                        [t.id for t in cluster_tickets],
                    )
                )

            if created_incidents_pending:
                db.commit()
        except SQLAlchemyError:
            db.rollback()
            raise

        for incident, cluster_label, title, ticket_ids in created_incidents_pending:
            db.refresh(incident)
            created_summaries.append(
                DiscoveredIncidentInfo(
                    incident_id=incident.id,
                    cluster_label=cluster_label,
                    title=title,
                    ticket_count=len(ticket_ids),
                    ticket_ids=ticket_ids,
                )
            )

        return IncidentDiscoveryResult(
            tickets_processed=tickets_processed,
            clusters_discovered=clusters_discovered,
            incidents_created=len(created_summaries),
            noise_ticket_count=noise_count,
            eps=eps,
            min_samples=min_samples,
            min_cluster_size=min_cluster_size,
            model_name=self.model_name,
            incidents=created_summaries,
        )


_service_instance: IncidentDiscoveryService | None = None
_service_lock = threading.Lock()


def get_incident_discovery_service() -> IncidentDiscoveryService:
    """FastAPI dependency returning a cached IncidentDiscoveryService instance."""
    global _service_instance
    if _service_instance is not None:
        return _service_instance

    with _service_lock:
        if _service_instance is None:
            settings = get_settings()
            _service_instance = IncidentDiscoveryService(
                model_name=settings.retrieval_model_name
            )
    return _service_instance


def reset_incident_discovery_service() -> None:
    """Clear the cached discovery service (useful for isolated tests)."""
    global _service_instance
    with _service_lock:
        _service_instance = None
