from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import get_current_active_user
from app.main import create_app
from app.models.user import User
from app.services.ml.queue_classifier import (
    ModelLoadError,
    ModelNotFoundError,
    QueueClassifierService,
    get_queue_classifier,
    reset_queue_classifier,
)


class _FakeLinearSVC:
    """Fake model mimicking LinearSVC (has decision_function, NO predict_proba)."""

    def predict(self, texts: list[str]) -> list[str]:
        return ["Billing and Payments" for _ in texts]

    def decision_function(self, texts: list[str]) -> list[list[float]]:
        # Raw margins must never be returned as confidence probabilities.
        return [[1.8, -0.4, 0.2] for _ in texts]


class _FakeProbabilisticModel:
    """Fake model exposing calibrated probability estimates."""

    def predict(self, texts: list[str]) -> list[str]:
        return ["Technical Support" for _ in texts]

    def predict_proba(self, texts: list[str]) -> list[list[float]]:
        return [[0.12, 0.88] for _ in texts]


def _fake_agent() -> User:
    return User(
        id=1,
        full_name="Test Support Agent",
        email="agent@example.com",
        role="agent",
        is_active=True,
    )


def _create_authed_app() -> object:
    test_app = create_app()
    test_app.dependency_overrides[get_current_active_user] = _fake_agent
    return test_app


@pytest.fixture
def fake_artifact(tmp_path: Path) -> Path:
    path = tmp_path / "queue_tfidf_linear_svc_balanced.joblib"
    path.write_bytes(b"placeholder")
    return path


@pytest.fixture(autouse=True)
def _reset_cached_service() -> None:
    reset_queue_classifier()
    yield
    reset_queue_classifier()


def test_default_model_path_resolves_relative_to_repo_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("QUEUE_MODEL_PATH", raising=False)
    get_settings.cache_clear()
    try:
        settings = get_settings()
        resolved = settings.resolved_queue_model_path
        assert resolved.is_absolute()
        assert resolved.parts[-3:] == (
            "ml",
            "artifacts",
            "queue_tfidf_linear_svc_balanced.joblib",
        )
        assert settings.queue_model_path == (
            "ml/artifacts/queue_tfidf_linear_svc_balanced.joblib"
        )
    finally:
        get_settings.cache_clear()


def test_model_loaded_lazily_and_only_once(fake_artifact: Path) -> None:
    service = QueueClassifierService(
        model_path=fake_artifact,
        model_name="tfidf_linear_svc_balanced",
    )
    assert service.is_loaded is False

    fake_model = _FakeLinearSVC()
    with patch(
        "app.services.ml.queue_classifier.joblib.load",
        return_value=fake_model,
    ) as mock_load:
        first = service.predict("Invoice charged twice this month.")
        second = service.predict("Need refund for duplicate billing.")

        assert mock_load.call_count == 1
        assert service.is_loaded is True
        assert first.predicted_queue == "Billing and Payments"
        assert second.predicted_queue == "Billing and Payments"
        # LinearSVC raw decision scores must never be treated as probabilities.
        assert first.confidence is None
        assert first.model_name == "tfidf_linear_svc_balanced"
        assert first.artifact_id == "queue_tfidf_linear_svc_balanced.joblib"


def test_probabilistic_model_returns_valid_confidence(fake_artifact: Path) -> None:
    service = QueueClassifierService(model_path=fake_artifact)
    with patch(
        "app.services.ml.queue_classifier.joblib.load",
        return_value=_FakeProbabilisticModel(),
    ):
        result = service.predict("Server returns HTTP 500.")
    assert result.predicted_queue == "Technical Support"
    assert result.confidence == 0.88


def test_missing_model_artifact_raises_and_returns_503(tmp_path: Path) -> None:
    missing_path = tmp_path / "does_not_exist.joblib"
    service = QueueClassifierService(model_path=missing_path)

    with pytest.raises(ModelNotFoundError):
        service.predict("Any valid ticket text.")

    test_app = _create_authed_app()
    test_app.dependency_overrides[get_queue_classifier] = lambda: service
    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/queue",
            json={"text": "Cannot access billing portal."},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Queue classification model artifact is unavailable."
    )
    assert str(missing_path) not in response.text


def test_model_load_error_does_not_leak_internals(fake_artifact: Path) -> None:
    service = QueueClassifierService(model_path=fake_artifact)
    with patch(
        "app.services.ml.queue_classifier.joblib.load",
        side_effect=RuntimeError("secret_internal_pickle_trace"),
    ):
        with pytest.raises(ModelLoadError):
            service.predict("Test text")

        test_app = _create_authed_app()
        test_app.dependency_overrides[get_queue_classifier] = lambda: service
        with TestClient(test_app) as client:
            response = client.post(
                "/api/v1/predictions/queue",
                json={"text": "Test text"},
            )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Queue classification model could not be loaded."
    )
    assert "secret_internal_pickle_trace" not in response.text


def test_prediction_api_valid_response_structure(fake_artifact: Path) -> None:
    service = QueueClassifierService(
        model_path=fake_artifact,
        model_name="tfidf_linear_svc_balanced",
    )
    test_app = _create_authed_app()
    test_app.dependency_overrides[get_queue_classifier] = lambda: service

    with patch(
        "app.services.ml.queue_classifier.joblib.load",
        return_value=_FakeLinearSVC(),
    ):
        with TestClient(test_app) as client:
            response = client.post(
                "/api/v1/predictions/queue",
                json={"text": "  My invoice shows an incorrect total.  "},
            )

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {
        "predicted_queue",
        "model_name",
        "artifact_id",
        "confidence",
    }
    assert body["predicted_queue"] == "Billing and Payments"
    assert body["model_name"] == "tfidf_linear_svc_balanced"
    assert body["artifact_id"] == "queue_tfidf_linear_svc_balanced.joblib"
    assert body["confidence"] is None


def test_prediction_service_error_returns_500_without_leaking(
    fake_artifact: Path,
) -> None:
    broken_model = MagicMock()
    broken_model.predict.side_effect = RuntimeError("internal_numpy_secret")

    service = QueueClassifierService(model_path=fake_artifact)
    test_app = _create_authed_app()
    test_app.dependency_overrides[get_queue_classifier] = lambda: service

    with patch(
        "app.services.ml.queue_classifier.joblib.load",
        return_value=broken_model,
    ):
        with TestClient(test_app) as client:
            response = client.post(
                "/api/v1/predictions/queue",
                json={"text": "Valid ticket text."},
            )

    assert response.status_code == 500
    assert response.json()["detail"] == "Queue prediction failed."
    assert "internal_numpy_secret" not in response.text


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {},
        {"text": ""},
        {"text": "   \n\t  "},
        {"text": None},
    ],
)
def test_prediction_api_rejects_empty_text(invalid_payload: dict) -> None:
    test_app = _create_authed_app()
    with TestClient(test_app) as client:
        response = client.post("/api/v1/predictions/queue", json=invalid_payload)
    assert response.status_code == 422


def test_prediction_route_present_in_openapi_and_docs() -> None:
    test_app = create_app()
    with TestClient(test_app) as client:
        assert client.get("/docs").status_code == 200
        paths = client.get("/openapi.json").json()["paths"]
        assert "/api/v1/predictions/queue" in paths
        assert "post" in paths["/api/v1/predictions/queue"]
