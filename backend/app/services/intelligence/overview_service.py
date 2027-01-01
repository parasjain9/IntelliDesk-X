from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.incident import Incident
from app.models.knowledge_chunk import KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument
from app.models.ticket import Ticket

_TICKET_STATUS_KEYS = ("open", "in_progress", "resolved", "closed")
_INCIDENT_STATUS_KEYS = ("open", "investigating", "resolved", "closed")


def _build_model_availability() -> list[dict[str, Any]]:
    """Inspect configured artifacts and flags without loading models or leaking paths."""
    settings = get_settings()

    queue_path = settings.resolved_queue_model_path
    queue_ready = queue_path.exists() and queue_path.is_file()

    priority_path = settings.resolved_priority_model_path
    priority_ready = priority_path.exists() and priority_path.is_file()

    records_path = settings.resolved_retrieval_records_path
    embeddings_path = settings.resolved_retrieval_embeddings_path
    retrieval_ready = (
        records_path.exists()
        and records_path.is_file()
        and embeddings_path.exists()
        and embeddings_path.is_file()
    )

    llm_ready = bool((settings.llm_api_key or "").strip())

    return [
        {
            "key": "queue_classifier",
            "name": "Queue Classifier",
            "task": "Ticket category / queue prediction",
            "model_name": settings.queue_model_name,
            "available": queue_ready,
            "confidence_supported": False,
            "status_detail": (
                "Artifact present (loads lazily on first request)"
                if queue_ready
                else "Model artifact file not found"
            ),
            "notes": (
                "Balanced LinearSVC does not expose calibrated probabilities; "
                "confidence is intentionally omitted."
            ),
        },
        {
            "key": "priority_predictor",
            "name": "Priority Predictor",
            "task": "Ticket priority prediction",
            "model_name": settings.priority_model_name,
            "available": priority_ready,
            "confidence_supported": False,
            "status_detail": (
                "Artifact present (loads lazily on first request)"
                if priority_ready
                else "Model artifact file not found"
            ),
            "notes": (
                "Trained on low, medium, and high labels only (no urgent class); "
                "no calibrated confidence score."
            ),
        },
        {
            "key": "sentiment_analyzer",
            "name": "Sentiment Analyzer",
            "task": "Multilingual sentiment classification",
            "model_name": settings.sentiment_model_name,
            "available": True,
            "confidence_supported": True,
            "status_detail": "Pretrained HuggingFace model (loads lazily; softmax probabilities)",
            "notes": "Pretrained inference-only model; not fine-tuned on IntelliDesk X tickets.",
        },
        {
            "key": "similar_ticket_retriever",
            "name": "Similar Ticket Retrieval",
            "task": "Historical ticket semantic search",
            "model_name": settings.retrieval_model_name,
            "available": retrieval_ready,
            "confidence_supported": False,
            "status_detail": (
                "Retrieval records & embeddings present (cosine similarity)"
                if retrieval_ready
                else "Retrieval artifact files missing"
            ),
            "notes": "Indexes training-split historical records only; similarity score is cosine distance inverse.",
        },
        {
            "key": "incident_discovery",
            "name": "Incident Discovery",
            "task": "Admin-triggered DBSCAN ticket clustering",
            "model_name": settings.retrieval_model_name,
            "available": True,
            "confidence_supported": False,
            "status_detail": "Available for admin-triggered execution (lazy model load)",
            "notes": "Runs only on unassigned tickets; never executes automatically on page load.",
        },
        {
            "key": "rag_assistant",
            "name": "RAG Resolution Assistant",
            "task": "Grounded answer generation via OpenAI-compatible API",
            "model_name": settings.llm_model,
            "available": llm_ready,
            "confidence_supported": False,
            "status_detail": (
                "LLM provider API key configured"
                if llm_ready
                else "LLM_API_KEY not configured on backend"
            ),
            "notes": "Skips LLM call whenever zero pgvector chunks meet the similarity threshold.",
        },
    ]


def _grouped_counts(db: Session, column: Any, *, limit: int = 12) -> list[dict[str, Any]]:
    rows = db.execute(
        select(column, func.count(Ticket.id).label("cnt"))
        .group_by(column)
        .order_by(func.count(Ticket.id).desc())
        .limit(limit)
    ).all()
    return [
        {"label": str(val) if val is not None and str(val).strip() else "Unset", "count": int(cnt)}
        for val, cnt in rows
    ]


def get_intelligence_overview(db: Session) -> dict[str, Any]:
    """Compute real database-backed AI, ticket, incident, and customer insights."""
    # Ticket status counts
    ticket_status_counts = {key: 0 for key in _TICKET_STATUS_KEYS}
    ticket_total = 0
    for row_status, row_count in db.execute(
        select(Ticket.status, func.count(Ticket.id)).group_by(Ticket.status)
    ).all():
        numeric = int(row_count)
        ticket_total += numeric
        if row_status in ticket_status_counts:
            ticket_status_counts[row_status] = numeric

    cutoff_7d = datetime.now(timezone.utc) - timedelta(days=7)
    recent_7d_count = int(
        db.scalar(
            select(func.count(Ticket.id)).where(Ticket.created_at >= cutoff_7d)
        )
        or 0
    )
    unassigned_to_incident_count = int(
        db.scalar(
            select(func.count(Ticket.id)).where(Ticket.incident_id.is_(None))
        )
        or 0
    )

    completed_tickets = ticket_status_counts["resolved"] + ticket_status_counts["closed"]
    resolution_rate_pct = (
        round((completed_tickets / ticket_total) * 100.0, 1)
        if ticket_total > 0
        else 0.0
    )

    # Incident counts
    incident_status_counts = {key: 0 for key in _INCIDENT_STATUS_KEYS}
    incident_total = 0
    for row_status, row_count in db.execute(
        select(Incident.status, func.count(Incident.id)).group_by(Incident.status)
    ).all():
        numeric = int(row_count)
        incident_total += numeric
        if row_status in incident_status_counts:
            incident_status_counts[row_status] = numeric

    discovered_cluster_count = int(
        db.scalar(
            select(func.count(Incident.id)).where(Incident.cluster_label.is_not(None))
        )
        or 0
    )

    # Knowledge counts
    total_documents = int(db.scalar(select(func.count(KnowledgeDocument.id))) or 0)
    chunk_rows = db.execute(
        select(KnowledgeChunk.source_type, func.count(KnowledgeChunk.id)).group_by(
            KnowledgeChunk.source_type
        )
    ).all()
    chunk_total = sum(int(cnt) for _src, cnt in chunk_rows)
    chunks_by_source = [
        {"label": str(src), "count": int(cnt)} for src, cnt in chunk_rows
    ]

    # Anonymized customer volume (no emails or PII)
    customer_rows = db.execute(
        select(
            Ticket.created_by_id,
            func.count(Ticket.id).label("total"),
            func.sum(case((Ticket.status == "open", 1), else_=0)).label("open_cnt"),
            func.sum(
                case((Ticket.status.in_(("resolved", "closed")), 1), else_=0)
            ).label("resolved_cnt"),
        )
        .group_by(Ticket.created_by_id)
        .order_by(func.count(Ticket.id).desc())
        .limit(10)
    ).all()
    top_customers = [
        {
            "customer_id": int(cust_id) if cust_id is not None else None,
            "total_tickets": int(total or 0),
            "open_tickets": int(open_cnt or 0),
            "resolved_tickets": int(resolved_cnt or 0),
        }
        for cust_id, total, open_cnt, resolved_cnt in customer_rows
    ]

    # Support agent workload
    agent_rows = db.execute(
        select(
            Ticket.assigned_to_id,
            func.count(Ticket.id).label("assigned"),
            func.sum(
                case((Ticket.status.in_(("open", "in_progress")), 1), else_=0)
            ).label("active_cnt"),
            func.sum(
                case((Ticket.status.in_(("resolved", "closed")), 1), else_=0)
            ).label("resolved_cnt"),
        )
        .group_by(Ticket.assigned_to_id)
        .order_by(func.count(Ticket.id).desc())
        .limit(10)
    ).all()
    agent_workload = [
        {
            "agent_id": int(agent_id) if agent_id is not None else None,
            "assigned_tickets": int(assigned or 0),
            "active_tickets": int(active_cnt or 0),
            "resolved_tickets": int(resolved_cnt or 0),
        }
        for agent_id, assigned, active_cnt, resolved_cnt in agent_rows
    ]

    # Repeated exact ticket subjects (count >= 2)
    subject_rows = db.execute(
        select(Ticket.subject, func.count(Ticket.id).label("cnt"))
        .group_by(Ticket.subject)
        .having(func.count(Ticket.id) >= 2)
        .order_by(func.count(Ticket.id).desc())
        .limit(10)
    ).all()
    recurring_subjects = [
        {"subject": str(subject), "count": int(cnt)} for subject, cnt in subject_rows
    ]

    return {
        "models": _build_model_availability(),
        "tickets": {
            "total": ticket_total,
            **ticket_status_counts,
            "recent_7d_count": recent_7d_count,
            "unassigned_to_incident_count": unassigned_to_incident_count,
            "resolution_rate_pct": resolution_rate_pct,
            "by_queue": _grouped_counts(db, Ticket.queue),
            "by_priority": _grouped_counts(db, Ticket.priority),
            "by_sentiment": _grouped_counts(db, Ticket.sentiment),
            "by_language": _grouped_counts(db, Ticket.language),
        },
        "incidents": {
            "total": incident_total,
            **incident_status_counts,
            "discovered_cluster_count": discovered_cluster_count,
        },
        "knowledge": {
            "total_documents": total_documents,
            "total_chunks": chunk_total,
            "by_source_type": chunks_by_source,
        },
        "customer_intelligence": {
            "top_customers": top_customers,
            "agent_workload": agent_workload,
            "recurring_subjects": recurring_subjects,
        },
        "retrieval_telemetry_available": False,
        "dataset_limitations": [
            "No query-level AI or retrieval telemetry table exists yet, so usage counts and latency metrics are unavailable.",
            "LinearSVC queue and priority classifiers do not emit calibrated probability confidence scores.",
            "The trained priority model covers low, medium, and high labels only (no urgent class).",
            "Recurring issue detection groups exact ticket subjects; semantic clustering requires running admin-triggered DBSCAN Incident Discovery.",
            "Customer intelligence anonymizes users to numeric IDs and omits PII such as email addresses.",
        ],
    }
