from collections.abc import Generator
from unittest.mock import AsyncMock, MagicMock, patch

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session, sessionmaker
from starlette.requests import Request

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.core.rate_limit import (
    RateLimitExceededError,
    RateLimitUnavailableError,
    RedisRateLimitBackend,
    enforce_rate_limit,
    get_client_ip,
    reset_rate_limiters,
)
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
    SimilarTicketResult,
    SimilarTicketRetrieverService,
    get_similar_ticket_retriever,
)
from app.services.rag.llm_adapter import OpenAICompatibleLLMAdapter, get_llm_adapter
from app.services.rag.rag_service import RAGResult

TEST_JWT_SECRET = "test-only-revocation-secret-key-not-prod-32b"


def _make_request(client_host: str, x_forwarded_for: str | None = None) -> Request:
    headers: list[tuple[bytes, bytes]] = []
    if x_forwarded_for is not None:
        headers.append((b"x-forwarded-for", x_forwarded_for.encode("latin-1")))
    scope = {
        "type": "http",
        "method": "POST",
        "path": "/api/v1/auth/login",
        "headers": headers,
        "client": (client_host, 12345),
    }
    return Request(scope)


@pytest.fixture
def env(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("EMAIL_VERIFICATION_ENABLED", "false")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.setenv("RESEND_API_KEY", "re_test_key_never_logged")
    monkeypatch.setenv("RESEND_FROM_EMAIL", "IntelliDesk X <noreply@test.example>")
    monkeypatch.setenv("FRONTEND_BASE_URL", "http://localhost:5173")
    get_settings.cache_clear()
    reset_rate_limiters()

    engine = create_db_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)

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
        model_name="test-sentiment",
    )
    similar_mock = MagicMock(spec=SimilarTicketRetrieverService)
    similar_mock.retrieve.return_value = SimilarTicketResult(
        query="test",
        results=[],
        model_name="test-retriever",
        top_k=5,
        similarity_threshold=0.30,
    )
    llm_mock = MagicMock(spec=OpenAICompatibleLLMAdapter)
    llm_mock.model_name = "test-llm"

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db
    test_app.dependency_overrides[get_queue_classifier] = lambda: queue_mock
    test_app.dependency_overrides[get_priority_predictor] = lambda: priority_mock
    test_app.dependency_overrides[get_sentiment_analyzer] = lambda: sentiment_mock
    test_app.dependency_overrides[get_similar_ticket_retriever] = lambda: similar_mock
    test_app.dependency_overrides[get_llm_adapter] = lambda: llm_mock

    with TestClient(test_app) as client:
        yield client, session_factory

    test_app.dependency_overrides.clear()
    engine.dispose()
    reset_rate_limiters()
    get_settings.cache_clear()


def _seed_user(
    session_factory: sessionmaker[Session],
    *,
    email: str,
    password: str = "OldStrongPass123!",
    role: str = "customer",
    is_email_verified: bool = True,
) -> User:
    with session_factory() as db:
        user = User(
            full_name=f"{role.title()} User",
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
            is_email_verified=is_email_verified,
            token_version=0,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def test_jwt_revocation_on_password_reset(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    user = _seed_user(session_factory, email="alice@example.com")

    # 1. Login issues token with tv=0.
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "OldStrongPass123!"},
    )
    assert login_res.status_code == 200
    old_token = login_res.json()["access_token"]
    old_claims = jwt.decode(
        old_token, TEST_JWT_SECRET, algorithms=["HS256"]
    )
    assert old_claims["tv"] == 0

    # 2. Old token is valid BEFORE password reset.
    before_me = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"}
    )
    assert before_me.status_code == 200

    # 3. Request password reset & extract token from mocked email send.
    with patch("app.services.email_service.send_password_reset_email") as mock_send:
        forgot = client.post(
            "/api/v1/auth/forgot-password",
            json={"email": "alice@example.com"},
        )
    assert forgot.status_code == 200
    reset_url: str = mock_send.call_args.kwargs["reset_url"]
    raw_reset_token = reset_url.split("token=", 1)[1]

    # 4. Complete password reset -> token_version incremented.
    reset_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_reset_token, "new_password": "NewStrongPass456!"},
    )
    assert reset_res.status_code == 200

    with session_factory() as db:
        refreshed = db.get(User, user.id)
        assert refreshed is not None
        assert refreshed.token_version == 1

    # 5. Old JWT issued before reset is now rejected with 401.
    after_me = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"}
    )
    assert after_me.status_code == 401
    assert "revoked" in after_me.json()["detail"].lower()

    # 6. New login after reset works and issues tv=1.
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "NewStrongPass456!"},
    )
    assert new_login.status_code == 200
    new_token = new_login.json()["access_token"]
    new_claims = jwt.decode(new_token, TEST_JWT_SECRET, algorithms=["HS256"])
    assert new_claims["tv"] == 1
    assert (
        client.get(
            "/api/v1/auth/me", headers={"Authorization": f"Bearer {new_token}"}
        ).status_code
        == 200
    )


def test_legacy_jwt_without_tv_claim_rejected(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    user = _seed_user(session_factory, email="legacy@example.com")
    legacy_token = jwt.encode(
        {"sub": str(user.id), "exp": 9999999999},
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    res = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {legacy_token}"}
    )
    assert res.status_code == 401


def test_trusted_proxy_ip_resolution_prevents_spoofing() -> None:
    # Untrusted peer: X-Forwarded-For MUST be ignored.
    untrusted_req = _make_request("203.0.113.50", "198.51.100.1")
    assert get_client_ip(untrusted_req, "") == "203.0.113.50"
    assert get_client_ip(untrusted_req, "10.0.0.0/8") == "203.0.113.50"

    # Trusted proxy chain: ignore spoofed leftmost IP, pick first untrusted from right.
    proxied_req = _make_request("10.0.0.5", "1.1.1.1, 198.51.100.99, 10.0.0.2")
    assert get_client_ip(proxied_req, "10.0.0.0/8") == "198.51.100.99"

    # Single trusted proxy with one forwarded client IP.
    single_proxy = _make_request("127.0.0.1", "192.0.2.42")
    assert get_client_ip(single_proxy, "127.0.0.1") == "192.0.2.42"


@pytest.mark.parametrize(
    ("env_var", "path", "payload", "limit"),
    [
        (
            "RATE_LIMIT_LOGIN_MAX_REQUESTS",
            "/api/v1/auth/login",
            {"email": "unknown@example.com", "password": "WrongPassword!"},
            2,
        ),
        (
            "RATE_LIMIT_REGISTER_MAX_REQUESTS",
            "/api/v1/auth/register",
            {
                "full_name": "Spam",
                "email": "not-valid-or-dup@example.com",
                "password": "StrongPassword123!",
            },
            2,
        ),
        (
            "RATE_LIMIT_VERIFY_EMAIL_MAX_REQUESTS",
            "/api/v1/auth/verify-email",
            {"email": "unknown@example.com", "otp_code": "123456"},
            2,
        ),
        (
            "RATE_LIMIT_RESEND_OTP_MAX_REQUESTS",
            "/api/v1/auth/resend-verification-otp",
            {"email": "unknown@example.com"},
            2,
        ),
    ],
)
def test_auth_endpoints_enforce_rate_limits_with_retry_after(
    env: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
    env_var: str,
    path: str,
    payload: dict,
    limit: int,
) -> None:
    client, _ = env
    monkeypatch.setenv(env_var, str(limit))
    get_settings.cache_clear()
    reset_rate_limiters()

    for _ in range(limit):
        res = client.post(path, json=payload)
        assert res.status_code != 429

    blocked = client.post(path, json=payload)
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1


def test_ai_endpoints_enforce_rate_limits_after_rbac(
    env: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="agent@example.com", role="agent")
    _seed_user(session_factory, email="cust@example.com", role="customer")

    monkeypatch.setenv("RATE_LIMIT_PREDICTIONS_MAX_REQUESTS", "2")
    monkeypatch.setenv("RATE_LIMIT_RAG_MAX_REQUESTS", "1")
    monkeypatch.setenv("RATE_LIMIT_INTELLIGENCE_MAX_REQUESTS", "1")
    get_settings.cache_clear()
    reset_rate_limiters()

    agent_token = client.post(
        "/api/v1/auth/login",
        json={"email": "agent@example.com", "password": "OldStrongPass123!"},
    ).json()["access_token"]
    cust_token = client.post(
        "/api/v1/auth/login",
        json={"email": "cust@example.com", "password": "OldStrongPass123!"},
    ).json()["access_token"]

    agent_headers = {"Authorization": f"Bearer {agent_token}"}
    cust_headers = {"Authorization": f"Bearer {cust_token}"}

    # Customer still hits 403 before rate limiting.
    assert (
        client.post(
            "/api/v1/predictions/queue",
            json={"text": "billing"},
            headers=cust_headers,
        ).status_code
        == 403
    )

    # Agent predictions limit (2 per window).
    assert (
        client.post(
            "/api/v1/predictions/queue",
            json={"text": "billing"},
            headers=agent_headers,
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/predictions/priority",
            json={"text": "billing"},
            headers=agent_headers,
        ).status_code
        == 200
    )
    pred_429 = client.post(
        "/api/v1/predictions/sentiment",
        json={"text": "billing"},
        headers=agent_headers,
    )
    assert pred_429.status_code == 429
    assert int(pred_429.headers["Retry-After"]) >= 1

    rag_result = RAGResult(
        query="billing",
        answer="Grounded reply",
        sources=[],
        model_name=None,
        retrieval_count=0,
        insufficient_context=True,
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
        assert (
            client.post(
                "/api/v1/rag/ask",
                json={"query": "billing"},
                headers=agent_headers,
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/rag/ask",
                json={"query": "billing"},
                headers=agent_headers,
            ).status_code
            == 429
        )

        assert (
            client.post(
                "/api/v1/intelligence/analyze",
                json={"text": "billing"},
                headers=agent_headers,
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/intelligence/analyze",
                json={"text": "billing"},
                headers=agent_headers,
            ).status_code
            == 429
        )


def test_redis_backend_atomic_check_and_fail_closed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    backend = RedisRateLimitBackend("redis://redis.example:6379/0")
    fake_script = MagicMock(side_effect=[[1, 60], [2, 55]])
    backend._script = fake_script  # inject fake Lua script without requiring Redis

    backend.check_and_record(key="auth_login:ip:1.2.3.4", max_requests=1, window_seconds=60)
    with pytest.raises(RateLimitExceededError) as exc_info:
        backend.check_and_record(
            key="auth_login:ip:1.2.3.4", max_requests=1, window_seconds=60
        )
    assert exc_info.value.retry_after_seconds == 55

    # Production without REDIS_URL fails closed (never falls back to memory).
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://app:pw@db.intellidesk.example:5432/intellidesk_x",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "a" * 40)
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://app.intellidesk.example")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://app.intellidesk.example")
    monkeypatch.setenv("REDIS_URL", "redis://redis.intellidesk.example:6379/0")
    get_settings.cache_clear()
    try:
        with patch("app.core.rate_limit._get_redis_backend") as mock_get:
            mock_get.return_value.check_and_record.side_effect = (
                RateLimitUnavailableError("down")
            )
            with pytest.raises(RateLimitUnavailableError):
                enforce_rate_limit(
                    bucket="auth_login",
                    subject_key="ip:1.2.3.4",
                    max_requests=5,
                    window_seconds=60,
                )
    finally:
        get_settings.cache_clear()
