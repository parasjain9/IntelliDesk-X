from collections.abc import Generator
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import create_db_engine, create_session_factory, get_db
from app.core.rate_limit import reset_rate_limiters
from app.main import app, create_app

client = TestClient(app)


def test_root_returns_project_info_and_status() -> None:
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["project"] == "IntelliDesk X"
    assert payload["status"] == "ok"
    assert "version" in payload
    assert "environment" in payload


def test_health_check_returns_healthy() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_cors_allows_configured_origin() -> None:
    origin = "http://localhost:5173"
    response = client.get("/health", headers={"Origin": origin})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == origin


def test_readiness_returns_200_when_db_and_redis_healthy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("REDIS_URL", "redis://secret-user:secret-pass@redis.internal:6379/0")
    get_settings.cache_clear()
    reset_rate_limiters()

    engine = create_db_engine("sqlite:///:memory:")
    session_factory = create_session_factory(engine)
    closed_flag = {"closed": False}

    def _override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()
            closed_flag["closed"] = True

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db

    fake_redis = MagicMock()
    fake_redis.ping.return_value = True

    try:
        with (
            patch("redis.Redis.from_url", return_value=fake_redis) as mock_from_url,
            TestClient(test_app) as test_client,
        ):
            response = test_client.get("/health/ready")
    finally:
        test_app.dependency_overrides.clear()
        engine.dispose()
        reset_rate_limiters()
        get_settings.cache_clear()

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "dependencies": {
            "database": "healthy",
            "redis": "healthy",
        },
    }
    assert closed_flag["closed"] is True
    assert fake_redis.ping.call_count == 1
    assert "secret-pass" not in response.text
    assert "redis.internal" not in response.text
    # Ensure bounded timeouts were passed to the reused Redis client.
    call_kwargs = mock_from_url.call_args.kwargs
    assert call_kwargs["socket_connect_timeout"] == 2
    assert call_kwargs["socket_timeout"] == 2


def test_readiness_returns_503_when_database_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("REDIS_URL", "redis://redis.internal:6379/0")
    get_settings.cache_clear()
    reset_rate_limiters()

    closed_flag = {"closed": False}
    mock_db = MagicMock(spec=Session)
    mock_db.get_bind.return_value = None
    mock_db.execute.side_effect = OperationalError(
        "SELECT 1",
        {},
        Exception("postgresql://admin:db_secret_pw@db.internal:5432/prod"),
    )

    def _override_get_db() -> Generator[Session, None, None]:
        try:
            yield mock_db
        finally:
            mock_db.close()
            closed_flag["closed"] = True

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db

    fake_redis = MagicMock()
    fake_redis.ping.return_value = True

    try:
        with (
            patch("redis.Redis.from_url", return_value=fake_redis),
            TestClient(test_app) as test_client,
        ):
            response = test_client.get("/health/ready")
            # Liveness /health remains independent of database failure.
            liveness = test_client.get("/health")
    finally:
        test_app.dependency_overrides.clear()
        reset_rate_limiters()
        get_settings.cache_clear()

    assert liveness.status_code == 200
    assert liveness.json() == {"status": "healthy"}
    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "dependencies": {
            "database": "unhealthy",
            "redis": "healthy",
        },
    }
    assert closed_flag["closed"] is True
    assert mock_db.rollback.call_count == 1
    assert mock_db.close.call_count == 1
    assert "db_secret_pw" not in response.text
    assert "db.internal" not in response.text


def test_readiness_returns_503_when_redis_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("REDIS_URL", "redis://:redis_secret_pw@redis.internal:6379/0")
    get_settings.cache_clear()
    reset_rate_limiters()

    engine = create_db_engine("sqlite:///:memory:")
    session_factory = create_session_factory(engine)

    def _override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db

    fake_redis = MagicMock()
    fake_redis.ping.side_effect = ConnectionError("redis_secret_pw refused at redis.internal")

    try:
        with (
            patch("redis.Redis.from_url", return_value=fake_redis),
            TestClient(test_app) as test_client,
        ):
            response = test_client.get("/health/ready")
    finally:
        test_app.dependency_overrides.clear()
        engine.dispose()
        reset_rate_limiters()
        get_settings.cache_clear()

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "dependencies": {
            "database": "healthy",
            "redis": "unhealthy",
        },
    }
    assert "redis_secret_pw" not in response.text
    assert "redis.internal" not in response.text
