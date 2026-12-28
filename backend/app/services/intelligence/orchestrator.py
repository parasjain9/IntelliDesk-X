import asyncio

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.schemas.intelligence import (
    ComponentResult,
    IntelligenceResponse,
    IntelligenceSource,
    RelatedIncidentItem,
)
from app.schemas.prediction import (
    PriorityPredictionResponse,
    QueuePredictionResponse,
    SentimentPredictionResponse,
    SimilarTicketItem,
)
from app.services import incident_service
from app.services.ml.priority_predictor import (
    PriorityModelLoadError,
    PriorityModelNotFoundError,
    PriorityPredictionError,
    PriorityPredictorService,
)
from app.services.ml.queue_classifier import (
    ModelLoadError,
    ModelNotFoundError,
    PredictionError,
    QueueClassifierService,
)
from app.services.ml.sentiment_analyzer import (
    SentimentAnalyzerService,
    SentimentModelLoadError,
    SentimentPredictionError,
)
from app.services.ml.similar_ticket_retriever import (
    RetrievalArtifactLoadError,
    RetrievalArtifactNotFoundError,
    RetrievalError,
    SimilarTicketRetrieverService,
)
from app.services.rag import rag_service
from app.services.rag.llm_adapter import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMProviderError,
    LLMTimeoutError,
    OpenAICompatibleLLMAdapter,
)
from app.services.rag.rag_service import RAGRetrievalError


def _classify_error(exc: BaseException) -> tuple[str, str]:
    """Map component exceptions to safe (error_category, detail) tuples."""
    if isinstance(exc, (ModelNotFoundError, PriorityModelNotFoundError)):
        return "model_not_found", "Model artifact is unavailable."
    if isinstance(exc, (ModelLoadError, PriorityModelLoadError, SentimentModelLoadError)):
        return "model_load_error", "Model could not be loaded."
    if isinstance(exc, RetrievalArtifactNotFoundError):
        return "artifact_not_found", "Retrieval artifacts are unavailable."
    if isinstance(exc, RetrievalArtifactLoadError):
        return "artifact_load_error", "Retrieval service could not be loaded."
    if isinstance(exc, (PredictionError, PriorityPredictionError, SentimentPredictionError)):
        return "prediction_error", "Prediction failed."
    if isinstance(exc, (RetrievalError, RAGRetrievalError)):
        return "retrieval_error", "Retrieval failed."
    if isinstance(exc, LLMConfigurationError):
        return "llm_not_configured", "LLM provider is not configured."
    if isinstance(exc, LLMTimeoutError):
        return "llm_timeout", "LLM provider request timed out."
    if isinstance(exc, LLMAuthenticationError):
        return "llm_auth_error", "LLM provider authentication failed."
    if isinstance(exc, LLMProviderError):
        return "llm_provider_error", "LLM provider returned an error or invalid response."
    if isinstance(exc, SQLAlchemyError):
        return "database_error", "Database lookup failed."
    return "unexpected_error", "Component failed unexpectedly."


def _hydrate_related_incidents(
    db: Session,
    sources: list[IntelligenceSource],
) -> tuple[list[RelatedIncidentItem] | None, ComponentResult]:
    """Resolve existing Incident records from retrieved RAG incident sources.

    Does NOT invoke automated DBSCAN incident discovery and never performs
    additional embedding passes.
    """
    incident_scores: dict[int, float] = {}
    for src in sources:
        if src.source_type == "incident" and src.source_id is not None:
            previous = incident_scores.get(src.source_id)
            if previous is None or src.similarity_score > previous:
                incident_scores[src.source_id] = src.similarity_score

    if not incident_scores:
        return (
            [],
            ComponentResult(
                status="insufficient_context",
                error_category="insufficient_context",
                detail="No related incidents found in retrieved context.",
            ),
        )

    related: list[RelatedIncidentItem] = []
    try:
        for incident_id, score in sorted(
            incident_scores.items(),
            key=lambda item: item[1],
            reverse=True,
        ):
            incident = incident_service.get_incident_by_id(db, incident_id)
            if incident is None:
                continue
            related.append(
                RelatedIncidentItem(
                    incident_id=incident.id,
                    title=incident.title,
                    status=incident.status,
                    severity=incident.severity,
                    similarity_score=score,
                )
            )
    except SQLAlchemyError as exc:
        category, detail = _classify_error(exc)
        return None, ComponentResult(
            status="failed",
            error_category=category,
            detail=detail,
        )

    if not related:
        return (
            [],
            ComponentResult(
                status="insufficient_context",
                error_category="insufficient_context",
                detail="Referenced incidents are no longer available.",
            ),
        )

    return related, ComponentResult(status="success")


async def analyze_ticket(
    ticket_text: str,
    *,
    db: Session,
    queue_classifier: QueueClassifierService,
    priority_predictor: PriorityPredictorService,
    sentiment_analyzer: SentimentAnalyzerService,
    similar_ticket_retriever: SimilarTicketRetrieverService,
    llm_adapter: OpenAICompatibleLLMAdapter,
    top_k: int = 5,
    similarity_threshold: float | None = None,
) -> IntelligenceResponse:
    """Coordinate all IntelliDesk X analysis services for a single ticket text.

    - Independent CPU/model prediction and retrieval tasks run concurrently
      in worker threads (they never share the SQLAlchemy Session).
    - RAG runs on the event-loop thread using the caller's Session.
    - Incident context is hydrated read-only from retrieved RAG incident
      sources (avoiding duplicate embedding calls and never triggering
      DBSCAN incident discovery).
    - Individual component failures are isolated and reported explicitly.
    """
    cleaned_text = " ".join(ticket_text.split()).strip()
    if not cleaned_text:
        raise ValueError("Ticket text cannot be empty or whitespace.")

    # Schedule independent non-DB services concurrently.
    queue_task = asyncio.to_thread(queue_classifier.predict, cleaned_text)
    priority_task = asyncio.to_thread(priority_predictor.predict, cleaned_text)
    sentiment_task = asyncio.to_thread(sentiment_analyzer.predict, cleaned_text)
    similar_task = asyncio.to_thread(
        similar_ticket_retriever.retrieve,
        cleaned_text,
        top_k=top_k,
        similarity_threshold=similarity_threshold,
    )

    # Run RAG generation on the event loop thread with the request's DB session.
    rag_outcome: object
    try:
        rag_outcome = await rag_service.generate_answer(
            db,
            cleaned_text,
            top_k=top_k,
            similarity_threshold=similarity_threshold,
            llm_adapter=llm_adapter,
        )
    except Exception as exc:
        rag_outcome = exc

    queue_outcome, priority_outcome, sentiment_outcome, similar_outcome = (
        await asyncio.gather(
            queue_task,
            priority_task,
            sentiment_task,
            similar_task,
            return_exceptions=True,
        )
    )

    component_status: dict[str, ComponentResult] = {}

    # 1. Queue classification result
    predicted_queue: QueuePredictionResponse | None = None
    if isinstance(queue_outcome, BaseException):
        category, detail = _classify_error(queue_outcome)
        component_status["queue"] = ComponentResult(
            status="failed",
            error_category=category,
            detail=detail,
        )
    else:
        predicted_queue = QueuePredictionResponse(
            predicted_queue=queue_outcome.predicted_queue,
            model_name=queue_outcome.model_name,
            artifact_id=queue_outcome.artifact_id,
            confidence=queue_outcome.confidence,
        )
        component_status["queue"] = ComponentResult(status="success")

    # 2. Priority prediction result
    predicted_priority: PriorityPredictionResponse | None = None
    if isinstance(priority_outcome, BaseException):
        category, detail = _classify_error(priority_outcome)
        component_status["priority"] = ComponentResult(
            status="failed",
            error_category=category,
            detail=detail,
        )
    else:
        predicted_priority = PriorityPredictionResponse(
            predicted_priority=priority_outcome.predicted_priority,
            model_name=priority_outcome.model_name,
            artifact_id=priority_outcome.artifact_id,
            confidence=priority_outcome.confidence,
        )
        component_status["priority"] = ComponentResult(status="success")

    # 3. Sentiment analysis result
    predicted_sentiment: SentimentPredictionResponse | None = None
    if isinstance(sentiment_outcome, BaseException):
        category, detail = _classify_error(sentiment_outcome)
        component_status["sentiment"] = ComponentResult(
            status="failed",
            error_category=category,
            detail=detail,
        )
    else:
        predicted_sentiment = SentimentPredictionResponse(
            predicted_sentiment=sentiment_outcome.predicted_sentiment,
            probabilities=sentiment_outcome.probabilities,
            model_name=sentiment_outcome.model_name,
        )
        component_status["sentiment"] = ComponentResult(status="success")

    # 4. Similar ticket retrieval result
    similar_tickets: list[SimilarTicketItem] | None = None
    if isinstance(similar_outcome, BaseException):
        category, detail = _classify_error(similar_outcome)
        component_status["similar_tickets"] = ComponentResult(
            status="failed",
            error_category=category,
            detail=detail,
        )
    else:
        similar_tickets = [
            SimilarTicketItem(
                record_id=item.record_id,
                subject=item.subject,
                body=item.body,
                similarity_score=item.similarity_score,
                queue=item.queue,
                priority=item.priority,
                language=item.language,
                resolution=item.resolution,
            )
            for item in similar_outcome.results
        ]
        if similar_tickets:
            component_status["similar_tickets"] = ComponentResult(status="success")
        else:
            component_status["similar_tickets"] = ComponentResult(
                status="insufficient_context",
                error_category="insufficient_context",
                detail="No similar tickets met the similarity threshold.",
            )

    # 5. RAG answer generation & 6. Related incident context (reusing retrieved sources)
    generated_answer: str | None = None
    retrieved_sources: list[IntelligenceSource] = []
    related_incidents: list[RelatedIncidentItem] | None = None

    if isinstance(rag_outcome, BaseException):
        category, detail = _classify_error(rag_outcome)
        component_status["rag"] = ComponentResult(
            status="failed",
            error_category=category,
            detail=detail,
        )
        component_status["related_incidents"] = ComponentResult(
            status="unavailable",
            error_category="retrieval_unavailable",
            detail="Incident context unavailable because RAG retrieval failed.",
        )
    else:
        retrieved_sources = [
            IntelligenceSource(
                source_type=src.source_type,
                source_id=src.source_id,
                similarity_score=src.similarity_score,
                excerpt=src.excerpt,
            )
            for src in rag_outcome.sources
        ]
        if rag_outcome.insufficient_context:
            generated_answer = rag_outcome.answer
            component_status["rag"] = ComponentResult(
                status="insufficient_context",
                error_category="insufficient_context",
                detail="Insufficient relevant historical context for grounded answer.",
            )
        else:
            generated_answer = rag_outcome.answer
            component_status["rag"] = ComponentResult(status="success")

        related_incidents, incident_status = _hydrate_related_incidents(
            db, retrieved_sources
        )
        component_status["related_incidents"] = incident_status

    partial_failure = any(
        result.status == "failed" for result in component_status.values()
    )

    return IntelligenceResponse(
        query=cleaned_text,
        predicted_queue=predicted_queue,
        predicted_priority=predicted_priority,
        predicted_sentiment=predicted_sentiment,
        similar_tickets=similar_tickets,
        related_incidents=related_incidents,
        generated_answer=generated_answer,
        retrieved_sources=retrieved_sources,
        component_status=component_status,
        partial_failure=partial_failure,
    )
