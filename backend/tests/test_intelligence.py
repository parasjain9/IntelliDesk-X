from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_active_user
from app.main import create_app
from app.models.incident import Incident
from app.models.user import User
from app.services.ml.priority_predictor import (
    PriorityPrediction,
    PriorityPredictorService,
    get_priority_predictor,
)
from app.services.ml.queue_classifier import (
    ModelLoadError,
    QueueClassifierService,
    QueuePrediction,
    get_queue_classifier,
)
from app.services.ml.sentiment_analyzer import (
    SentimentAnalyzerService,
    SentimentPrediction,
    get_sentiment_analyzer,
)
from app.services.ml.similar_ticket_retriever import (
    RetrievalArtifactNotFoundError,
    RetrievedTicket,
    SimilarTicketResult,
    SimilarTicketRetrieverService,
    get_similar_ticket_retriever,
)
from app.services.rag.llm_adapter import (
    LLMTimeoutError,
    OpenAICompatibleLLMAdapter,
    get_llm_adapter,
)
from app.services.rag.rag_service import RAGResult, RAGSource


def _build_mocks() -> dict[str, MagicMock]:
    queue_mock = MagicMock(spec=QueueClassifierService)
    queue_mock.predict.return_value = QueuePrediction(
        predicted_queue="Billing and Payments",
        model_name="tfidf_linear_svc_balanced",
        artifact_id="queue_tfidf_linear_svc_balanced.joblib",
        confidence=None,
    )

    priority_mock = MagicMock(spec=PriorityPredictorService)
    priority_mock.predict.return_value = PriorityPrediction(
        predicted_priority="high",
        model_name="priority_tfidf_linear_svc_balanced",
        artifact_id="priority_tfidf_linear_svc.joblib",
        confidence=None,
    )

    sentiment_mock = MagicMock(spec=SentimentAnalyzerService)
    sentiment_mock.predict.return_value = SentimentPrediction(
        predicted_sentiment="negative",
        probabilities={"positive": 0.05, "neutral": 0.15, "negative": 0.80},
        model_name="lxyuan/distilbert-base-multilingual-cased-sentiments-student",
    )

    similar_mock = MagicMock(spec=SimilarTicketRetrieverService)
    similar_mock.retrieve.return_value = SimilarTicketResult(
        query="Charged twice on invoice",
        results=[
            RetrievedTicket(
                record_id=25,
                subject="Duplicate invoice charge",
                body="I was charged twice.",
                similarity_score=0.92,
                queue="Billing and Payments",
                priority="high",
                language="en",
                resolution="Issued refund.",
            )
        ],
        model_name="paraphrase-multilingual-MiniLM-L12-v2",
        top_k=5,
        similarity_threshold=0.30,
    )

    llm_mock = MagicMock(spec=OpenAICompatibleLLMAdapter)
    llm_mock.model_name = "gpt-4o-mini-test"

    db_mock = MagicMock(spec=Session)

    return {
        "queue": queue_mock,
        "priority": priority_mock,
        "sentiment": sentiment_mock,
        "similar": similar_mock,
        "llm": llm_mock,
        "db": db_mock,
    }


def _sample_rag_result(*, include_incident: bool = True) -> RAGResult:
    sources = [
        RAGSource(
            source_type="ticket_resolution",
            source_id=101,
            similarity_score=0.91,
            excerpt="Refund issued for duplicate charge.",
        )
    ]
    if include_incident:
        sources.append(
            RAGSource(
                source_type="incident",
                source_id=7,
                similarity_score=0.84,
                excerpt="Billing webhook retried duplicate charges.",
            )
        )
    return RAGResult(
        query="Charged twice on invoice",
        answer="Historical evidence [Source 1] reports a refund was issued.",
        sources=sources,
        model_name="gpt-4o-mini-test",
        retrieval_count=len(sources),
        insufficient_context=False,
    )


@pytest.fixture
def env() -> Generator[tuple[TestClient, dict[str, MagicMock]], None, None]:
    mocks = _build_mocks()
    active_user = User(
        id=1,
        full_name="Test Agent",
        email="agent@example.com",
        role="agent",
        is_active=True,
    )

    test_app = create_app()
    test_app.dependency_overrides[get_current_active_user] = lambda: active_user
    test_app.dependency_overrides[get_db] = lambda: mocks["db"]
    test_app.dependency_overrides[get_queue_classifier] = lambda: mocks["queue"]
    test_app.dependency_overrides[get_priority_predictor] = lambda: mocks["priority"]
    test_app.dependency_overrides[get_sentiment_analyzer] = lambda: mocks["sentiment"]
    test_app.dependency_overrides[get_similar_ticket_retriever] = (
        lambda: mocks["similar"]
    )
    test_app.dependency_overrides[get_llm_adapter] = lambda: mocks["llm"]

    with TestClient(test_app) as client:
        yield client, mocks

    test_app.dependency_overrides.clear()


def test_successful_complete_analysis_and_no_auto_discovery(
    env: tuple[TestClient, dict[str, MagicMock]],
) -> None:
    client, _ = env
    fake_incident = Incident(
        id=7,
        title="Billing Webhook Retry Bug",
        status="investigating",
        severity="high",
    )

    with (
        patch(
            "app.services.intelligence.orchestrator.rag_service.generate_answer",
            new=AsyncMock(return_value=_sample_rag_result(include_incident=True)),
        ),
        patch(
            "app.services.intelligence.orchestrator.incident_service.get_incident_by_id",
            return_value=fake_incident,
        ),
        patch(
            "app.services.ml.incident_discovery.IncidentDiscoveryService.discover_incidents"
        ) as mock_discover,
    ):
        response = client.post(
            "/api/v1/intelligence/analyze",
            json={"text": "  Charged twice on invoice  ", "top_k": 5},
        )

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {
        "query",
        "predicted_queue",
        "predicted_priority",
        "predicted_sentiment",
        "similar_tickets",
        "related_incidents",
        "generated_answer",
        "retrieved_sources",
        "component_status",
        "partial_failure",
    }
    assert body["query"] == "Charged twice on invoice"
    assert body["partial_failure"] is False
    assert body["predicted_queue"]["predicted_queue"] == "Billing and Payments"
    assert body["predicted_priority"]["predicted_priority"] == "high"
    assert body["predicted_sentiment"]["predicted_sentiment"] == "negative"
    assert len(body["similar_tickets"]) == 1
    assert len(body["related_incidents"]) == 1
    assert body["related_incidents"][0]["incident_id"] == 7
    assert body["related_incidents"][0]["title"] == "Billing Webhook Retry Bug"
    assert "[Source 1]" in body["generated_answer"]
    assert len(body["retrieved_sources"]) == 2
    assert all(
        status["status"] == "success" for status in body["component_status"].values()
    )
    # Automated incident discovery MUST never be triggered by analyze.
    mock_discover.assert_not_called()


def test_individual_ml_component_failure_returns_partial_results(
    env: tuple[TestClient, dict[str, MagicMock]],
) -> None:
    client, mocks = env
    mocks["queue"].predict.side_effect = ModelLoadError("secret_pickle_path")

    with patch(
        "app.services.intelligence.orchestrator.rag_service.generate_answer",
        new=AsyncMock(return_value=_sample_rag_result(include_incident=False)),
    ):
        response = client.post(
            "/api/v1/intelligence/analyze",
            json={"text": "Charged twice on invoice"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["partial_failure"] is True
    assert body["predicted_queue"] is None
    assert body["component_status"]["queue"]["status"] == "failed"
    assert body["component_status"]["queue"]["error_category"] == "model_load_error"
    assert "secret_pickle_path" not in response.text

    # Other components still succeed.
    assert body["predicted_priority"]["predicted_priority"] == "high"
    assert body["predicted_sentiment"]["predicted_sentiment"] == "negative"
    assert len(body["similar_tickets"]) == 1
    assert body["generated_answer"] is not None


def test_retrieval_failure_isolated_from_other_components(
    env: tuple[TestClient, dict[str, MagicMock]],
) -> None:
    client, mocks = env
    mocks["similar"].retrieve.side_effect = RetrievalArtifactNotFoundError(
        "/secret/path/embeddings.npy"
    )

    with patch(
        "app.services.intelligence.orchestrator.rag_service.generate_answer",
        new=AsyncMock(return_value=_sample_rag_result(include_incident=False)),
    ):
        response = client.post(
            "/api/v1/intelligence/analyze",
            json={"text": "Charged twice on invoice"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["partial_failure"] is True
    assert body["similar_tickets"] is None
    assert body["component_status"]["similar_tickets"]["status"] == "failed"
    assert (
        body["component_status"]["similar_tickets"]["error_category"]
        == "artifact_not_found"
    )
    assert "/secret/path/embeddings.npy" not in response.text
    assert body["predicted_queue"]["predicted_queue"] == "Billing and Payments"


def test_llm_provider_failure_isolated_without_leaking_secret(
    env: tuple[TestClient, dict[str, MagicMock]],
) -> None:
    client, _ = env

    with patch(
        "app.services.intelligence.orchestrator.rag_service.generate_answer",
        new=AsyncMock(side_effect=LLMTimeoutError("timed out sk-secret-key")),
    ):
        response = client.post(
            "/api/v1/intelligence/analyze",
            json={"text": "Charged twice on invoice"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["partial_failure"] is True
    assert body["generated_answer"] is None
    assert body["retrieved_sources"] == []
    assert body["component_status"]["rag"]["status"] == "failed"
    assert body["component_status"]["rag"]["error_category"] == "llm_timeout"
    assert body["component_status"]["related_incidents"]["status"] == "unavailable"
    assert "sk-secret-key" not in response.text
    # Non-RAG components still succeeded.
    assert body["predicted_queue"]["predicted_queue"] == "Billing and Payments"
    assert body["predicted_priority"]["predicted_priority"] == "high"
    assert body["predicted_sentiment"]["predicted_sentiment"] == "negative"


def test_missing_incident_context_reported_honestly(
    env: tuple[TestClient, dict[str, MagicMock]],
) -> None:
    client, _ = env

    with patch(
        "app.services.intelligence.orchestrator.rag_service.generate_answer",
        new=AsyncMock(return_value=_sample_rag_result(include_incident=False)),
    ):
        response = client.post(
            "/api/v1/intelligence/analyze",
            json={"text": "Charged twice on invoice"},
        )

    assert response.status_code == 200
    body = response.json()
    assert body["partial_failure"] is False
    assert body["related_incidents"] == []
    assert (
        body["component_status"]["related_incidents"]["status"]
        == "insufficient_context"
    )


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {},
        {"text": ""},
        {"text": "   \n\t  "},
        {"text": None},
        {"text": "Valid", "top_k": 0},
        {"text": "Valid", "top_k": 21},
        {"text": "Valid", "similarity_threshold": -0.2},
        {"text": "Valid", "similarity_threshold": 1.2},
    ],
)
def test_analyze_rejects_invalid_input(
    env: tuple[TestClient, dict[str, MagicMock]],
    invalid_payload: dict,
) -> None:
    client, _ = env
    response = client.post("/api/v1/intelligence/analyze", json=invalid_payload)
    assert response.status_code == 422


def test_analyze_requires_authentication() -> None:
    test_app = create_app()
    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/intelligence/analyze",
            json={"text": "Hello support"},
        )
    assert response.status_code == 401


def test_analyze_endpoint_present_in_openapi_and_docs() -> None:
    test_app = create_app()
    with TestClient(test_app) as client:
        assert client.get("/docs").status_code == 200
        paths = client.get("/openapi.json").json()["paths"]
        assert "/api/v1/intelligence/analyze" in paths
        assert "post" in paths["/api/v1/intelligence/analyze"]
