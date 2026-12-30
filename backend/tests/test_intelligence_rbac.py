from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.main import create_app
from app.models.user import User
from app.services.auth_service import hash_password
from app.services.ml.priority_predictor import (
    PriorityPrediction,
    PriorityPredictorService,
    get_priority_predictor,
)
from app.services.ml.queue_classifier import (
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
    RetrievedTicket,
    SimilarTicketResult,
    SimilarTicketRetrieverService,
    get_similar_ticket_retriever,
)
from app.services.rag.llm_adapter import OpenAICompatibleLLMAdapter, get_llm_adapter
from app.services.rag.rag_service import RAGResult, RAGSource

TEST_JWT_SECRET = "test-only-rbac-secret-key-not-for-prod-32b"

PROTECTED_ENDPOINTS: list[tuple[str, dict]] = [
    ("/api/v1/predictions/queue", {"text": "Billing charge error"}),
    ("/api/v1/predictions/sentiment", {"text": "Billing charge error"}),
    ("/api/v1/predictions/priority", {"text": "Billing charge error"}),
    ("/api/v1/predictions/similar-tickets", {"text": "Billing charge error"}),
    ("/api/v1/rag/ask", {"query": "How was duplicate billing resolved?"}),
    ("/api/v1/intelligence/analyze", {"text": "Billing charge error"}),
]


@pytest.fixture
def rbac_env(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, dict[str, dict[str, str]], dict[str, MagicMock]], None, None]:
    """Spin up an isolated app using real JWT authentication & SQLite users."""
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("EMAIL_VERIFICATION_ENABLED", "false")
    get_settings.cache_clear()

    engine = create_db_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)

    with session_factory() as db:
        for role in ("customer", "agent", "admin"):
            db.add(
                User(
                    full_name=f"{role.title()} User",
                    email=f"{role}@example.com",
                    password_hash=hash_password("StrongPass123!"),
                    role=role,
                    is_active=True,
                    is_email_verified=True,
                )
            )
        db.commit()

    def _override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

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
        query="Billing charge error",
        results=[
            RetrievedTicket(
                record_id=1,
                subject="Historical Billing Issue",
                body="Confidential historical customer ticket body.",
                similarity_score=0.91,
                queue="Billing and Payments",
                priority="high",
                language="en",
                resolution="Confidential historical resolution.",
            )
        ],
        model_name="paraphrase-multilingual-MiniLM-L12-v2",
        top_k=5,
        similarity_threshold=0.30,
    )
    llm_mock = MagicMock(spec=OpenAICompatibleLLMAdapter)
    llm_mock.model_name = "gpt-4o-mini-test"

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db
    test_app.dependency_overrides[get_queue_classifier] = lambda: queue_mock
    test_app.dependency_overrides[get_priority_predictor] = lambda: priority_mock
    test_app.dependency_overrides[get_sentiment_analyzer] = lambda: sentiment_mock
    test_app.dependency_overrides[get_similar_ticket_retriever] = lambda: similar_mock
    test_app.dependency_overrides[get_llm_adapter] = lambda: llm_mock

    mocks = {
        "queue": queue_mock,
        "priority": priority_mock,
        "sentiment": sentiment_mock,
        "similar": similar_mock,
    }

    with TestClient(test_app) as client:
        headers: dict[str, dict[str, str]] = {}
        for role in ("customer", "agent", "admin"):
            res = client.post(
                "/api/v1/auth/login",
                json={"email": f"{role}@example.com", "password": "StrongPass123!"},
            )
            assert res.status_code == 200
            headers[role] = {"Authorization": f"Bearer {res.json()['access_token']}"}
        yield client, headers, mocks

    test_app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


@pytest.mark.parametrize(("path", "payload"), PROTECTED_ENDPOINTS)
def test_unauthenticated_requests_receive_401_and_do_not_run_services(
    rbac_env: tuple[TestClient, dict[str, dict[str, str]], dict[str, MagicMock]],
    path: str,
    payload: dict,
) -> None:
    client, _, mocks = rbac_env
    res = client.post(path, json=payload)
    assert res.status_code == 401
    assert "Confidential" not in res.text
    for mock_service in mocks.values():
        assert mock_service.method_calls == []


@pytest.mark.parametrize(("path", "payload"), PROTECTED_ENDPOINTS)
def test_customer_requests_receive_403_and_do_not_leak_data(
    rbac_env: tuple[TestClient, dict[str, dict[str, str]], dict[str, MagicMock]],
    path: str,
    payload: dict,
) -> None:
    client, headers, mocks = rbac_env
    res = client.post(path, json=payload, headers=headers["customer"])
    assert res.status_code == 403
    assert res.json()["detail"] == "Insufficient permissions."
    assert "Confidential" not in res.text
    for mock_service in mocks.values():
        assert mock_service.method_calls == []


@pytest.mark.parametrize("role", ["agent", "admin"])
@pytest.mark.parametrize(("path", "payload"), PROTECTED_ENDPOINTS)
def test_agent_and_admin_can_access_all_intelligence_endpoints(
    rbac_env: tuple[TestClient, dict[str, dict[str, str]], dict[str, MagicMock]],
    role: str,
    path: str,
    payload: dict,
) -> None:
    client, headers, _ = rbac_env
    rag_result = RAGResult(
        query="How was duplicate billing resolved?",
        answer="Historical evidence [Source 1] suggests checking the ledger.",
        sources=[
            RAGSource(
                source_type="ticket_resolution",
                source_id=1,
                similarity_score=0.91,
                excerpt="Refund issued.",
            )
        ],
        model_name="gpt-4o-mini-test",
        retrieval_count=1,
        insufficient_context=False,
    )

    with (
        patch(
            "app.services.rag.rag_service.generate_answer",
            new=AsyncMock(return_value=rag_result),
        ),
        patch(
            "app.services.intelligence.orchestrator.rag_service.generate_answer",
            new=AsyncMock(return_value=rag_result),
        ),
    ):
        res = client.post(path, json=payload, headers=headers[role])

    assert res.status_code == 200
