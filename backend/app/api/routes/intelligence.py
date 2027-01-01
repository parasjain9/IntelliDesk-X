from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import user_rate_limit
from app.core.security import require_role
from app.models.user import User
from app.schemas.intelligence import (
    IntelligenceOverviewResponse,
    IntelligenceRequest,
    IntelligenceResponse,
)
from app.services.intelligence import orchestrator, overview_service
from app.services.ml.priority_predictor import (
    PriorityPredictorService,
    get_priority_predictor,
)
from app.services.ml.queue_classifier import (
    QueueClassifierService,
    get_queue_classifier,
)
from app.services.ml.sentiment_analyzer import (
    SentimentAnalyzerService,
    get_sentiment_analyzer,
)
from app.services.ml.similar_ticket_retriever import (
    SimilarTicketRetrieverService,
    get_similar_ticket_retriever,
)
from app.services.rag.llm_adapter import OpenAICompatibleLLMAdapter, get_llm_adapter

router = APIRouter(prefix="/intelligence", tags=["Intelligence"])

_limit_intelligence = user_rate_limit(
    "intelligence",
    "rate_limit_intelligence_max_requests",
    "rate_limit_intelligence_window_seconds",
    allowed_roles=("agent", "admin"),
)


@router.get(
    "/overview",
    response_model=IntelligenceOverviewResponse,
    status_code=status.HTTP_200_OK,
)
def get_intelligence_overview(
    _current_user: User = Depends(require_role("agent", "admin")),
    db: Session = Depends(get_db),
) -> IntelligenceOverviewResponse:
    """Return read-only model availability, ticket, incident, and customer insights."""
    try:
        return IntelligenceOverviewResponse(
            **overview_service.get_intelligence_overview(db)
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="A database error occurred while loading intelligence insights.",
        ) from None


@router.post(
    "/analyze",
    response_model=IntelligenceResponse,
    status_code=status.HTTP_200_OK,
)
async def analyze_ticket(
    payload: IntelligenceRequest,
    _current_user: User = Depends(_limit_intelligence),
    db: Session = Depends(get_db),
    queue_classifier: QueueClassifierService = Depends(get_queue_classifier),
    priority_predictor: PriorityPredictorService = Depends(get_priority_predictor),
    sentiment_analyzer: SentimentAnalyzerService = Depends(get_sentiment_analyzer),
    similar_ticket_retriever: SimilarTicketRetrieverService = Depends(
        get_similar_ticket_retriever
    ),
    llm_adapter: OpenAICompatibleLLMAdapter = Depends(get_llm_adapter),
) -> IntelligenceResponse:
    """Run unified ticket intelligence analysis across all AI/ML/RAG services."""
    try:
        return await orchestrator.analyze_ticket(
            payload.text,
            db=db,
            queue_classifier=queue_classifier,
            priority_predictor=priority_predictor,
            sentiment_analyzer=sentiment_analyzer,
            similar_ticket_retriever=similar_ticket_retriever,
            llm_adapter=llm_adapter,
            top_k=payload.top_k,
            similarity_threshold=payload.similarity_threshold,
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid ticket analysis input.",
        ) from None
