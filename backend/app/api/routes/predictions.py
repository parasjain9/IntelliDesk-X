from fastapi import APIRouter, Depends, HTTPException, status

from app.core.rate_limit import user_rate_limit
from app.models.user import User
from app.schemas.prediction import (
    PriorityPredictionRequest,
    PriorityPredictionResponse,
    QueuePredictionRequest,
    QueuePredictionResponse,
    SentimentPredictionRequest,
    SentimentPredictionResponse,
    SimilarTicketItem,
    SimilarTicketRequest,
    SimilarTicketResponse,
)
from app.services.ml.priority_predictor import (
    PriorityModelLoadError,
    PriorityModelNotFoundError,
    PriorityPredictionError,
    PriorityPredictorService,
    get_priority_predictor,
)
from app.services.ml.queue_classifier import (
    ModelLoadError,
    ModelNotFoundError,
    PredictionError,
    QueueClassifierService,
    get_queue_classifier,
)
from app.services.ml.sentiment_analyzer import (
    SentimentAnalyzerService,
    SentimentModelLoadError,
    SentimentPredictionError,
    get_sentiment_analyzer,
)
from app.services.ml.similar_ticket_retriever import (
    RetrievalArtifactLoadError,
    RetrievalArtifactNotFoundError,
    RetrievalError,
    SimilarTicketRetrieverService,
    get_similar_ticket_retriever,
)

router = APIRouter(prefix="/predictions", tags=["Predictions"])

_limit_predictions = user_rate_limit(
    "predictions",
    "rate_limit_predictions_max_requests",
    "rate_limit_predictions_window_seconds",
    allowed_roles=("agent", "admin"),
)


@router.post(
    "/queue",
    response_model=QueuePredictionResponse,
    status_code=status.HTTP_200_OK,
)
def predict_queue(
    payload: QueuePredictionRequest,
    _current_user: User = Depends(_limit_predictions),
    classifier: QueueClassifierService = Depends(get_queue_classifier),
) -> QueuePredictionResponse:
    """Predict the target support queue for a ticket text."""
    try:
        result = classifier.predict(payload.text)
    except ModelNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Queue classification model artifact is unavailable.",
        ) from None
    except ModelLoadError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Queue classification model could not be loaded.",
        ) from None
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid prediction input.",
        ) from None
    except PredictionError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Queue prediction failed.",
        ) from None

    return QueuePredictionResponse(
        predicted_queue=result.predicted_queue,
        model_name=result.model_name,
        artifact_id=result.artifact_id,
        confidence=result.confidence,
    )


@router.post(
    "/sentiment",
    response_model=SentimentPredictionResponse,
    status_code=status.HTTP_200_OK,
)
def predict_sentiment(
    payload: SentimentPredictionRequest,
    _current_user: User = Depends(_limit_predictions),
    analyzer: SentimentAnalyzerService = Depends(get_sentiment_analyzer),
) -> SentimentPredictionResponse:
    """Predict sentiment (positive/neutral/negative) using a pretrained model."""
    try:
        result = analyzer.predict(payload.text)
    except SentimentModelLoadError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Sentiment analysis model could not be loaded.",
        ) from None
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid prediction input.",
        ) from None
    except SentimentPredictionError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Sentiment prediction failed.",
        ) from None

    return SentimentPredictionResponse(
        predicted_sentiment=result.predicted_sentiment,
        probabilities=result.probabilities,
        model_name=result.model_name,
    )


@router.post(
    "/priority",
    response_model=PriorityPredictionResponse,
    status_code=status.HTTP_200_OK,
)
def predict_priority(
    payload: PriorityPredictionRequest,
    _current_user: User = Depends(_limit_predictions),
    predictor: PriorityPredictorService = Depends(get_priority_predictor),
) -> PriorityPredictionResponse:
    """Predict ticket priority (low/medium/high) from ticket text."""
    try:
        result = predictor.predict(payload.text)
    except PriorityModelNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Priority prediction model artifact is unavailable.",
        ) from None
    except PriorityModelLoadError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Priority prediction model could not be loaded.",
        ) from None
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid prediction input.",
        ) from None
    except PriorityPredictionError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Priority prediction failed.",
        ) from None

    return PriorityPredictionResponse(
        predicted_priority=result.predicted_priority,
        model_name=result.model_name,
        artifact_id=result.artifact_id,
        confidence=result.confidence,
    )


@router.post(
    "/similar-tickets",
    response_model=SimilarTicketResponse,
    status_code=status.HTTP_200_OK,
)
def find_similar_tickets(
    payload: SimilarTicketRequest,
    _current_user: User = Depends(_limit_predictions),
    retriever: SimilarTicketRetrieverService = Depends(get_similar_ticket_retriever),
) -> SimilarTicketResponse:
    """Retrieve semantically similar historical support tickets."""
    try:
        result = retriever.retrieve(
            payload.text,
            top_k=payload.top_k,
            similarity_threshold=payload.similarity_threshold,
        )
    except RetrievalArtifactNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Similar ticket retrieval artifacts are unavailable.",
        ) from None
    except RetrievalArtifactLoadError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Similar ticket retrieval service could not be loaded.",
        ) from None
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid retrieval query.",
        ) from None
    except RetrievalError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Similar ticket retrieval failed.",
        ) from None

    items = [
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
        for item in result.results
    ]
    return SimilarTicketResponse(
        query=result.query,
        results=items,
        model_name=result.model_name,
        top_k=result.top_k,
        similarity_threshold=result.similarity_threshold,
        total_results=len(items),
    )
