from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.security import get_current_active_user
from app.main import create_app
from app.models.user import User
from app.services.ml.priority_predictor import (
    PriorityModelLoadError,
    PriorityModelNotFoundError,
    PriorityPredictorService,
    get_priority_predictor,
    reset_priority_predictor,
)


class _FakeLinearSVCPriority:
    """Fake model mimicking LinearSVC (decision_function only, no predict_proba)."""

    def __init__(self, label: str = "high") -> None:
        self._label = label

    def predict(self, texts: list[str]) -> list[str]:
        return [self._label for _ in texts]

    def decision_function(self, texts: list[str]) -> list[list[float]]:
        # Raw margins must never be treated as calibrated probabilities.
        return [[1.5, -0.2, 0.4] for _ in texts]


class _FakeCalibratedPriorityModel:
    def predict(self, texts: list[str]) -> list[str]:
        return ["medium" for _ in texts]

    def predict_proba(self, texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.72, 0.18] for _ in texts]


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
    path = tmp_path / "priority_tfidf_linear_svc.joblib"
    path.write_bytes(b"placeholder")
    return path


@pytest.fixture(autouse=True)
def _reset_cached_service() -> None:
    reset_priority_predictor()
    yield
    reset_priority_predictor()


def test_default_priority_model_path_resolves_relative_to_repo_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PRIORITY_MODEL_PATH", raising=False)
    get_settings.cache_clear()
    try:
        settings = get_settings()
        resolved = settings.resolved_priority_model_path
        assert resolved.is_absolute()
        assert resolved.parts[-3:] == (
            "ml",
            "artifacts",
            "priority_tfidf_linear_svc.joblib",
        )
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize("label", ["low", "medium", "high"])
def test_priority_prediction_api_success(fake_artifact: Path, label: str) -> None:
    service = PriorityPredictorService(
        model_path=fake_artifact,
        model_name="priority_tfidf_linear_svc_balanced",
    )
    test_app = _create_authed_app()
    test_app.dependency_overrides[get_priority_predictor] = lambda: service

    with patch(
        "app.services.ml.priority_predictor.joblib.load",
        return_value=_FakeLinearSVCPriority(label=label),
    ):
        with TestClient(test_app) as client:
            response = client.post(
                "/api/v1/predictions/priority",
                json={"text": "  Production outage affecting all logins!  "},
            )

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {
        "predicted_priority",
        "model_name",
        "artifact_id",
        "confidence",
    }
    assert body["predicted_priority"] == label
    assert body["model_name"] == "priority_tfidf_linear_svc_balanced"
    assert body["artifact_id"] == "priority_tfidf_linear_svc.joblib"
    assert body["confidence"] is None


def test_priority_lazy_loading_loads_only_once(fake_artifact: Path) -> None:
    service = PriorityPredictorService(model_path=fake_artifact)
    assert service.is_loaded is False

    with patch(
        "app.services.ml.priority_predictor.joblib.load",
        return_value=_FakeLinearSVCPriority("high"),
    ) as mock_load:
        first = service.predict("Critical database down.")
        second = service.predict("Payment gateway returning 503.")

    assert mock_load.call_count == 1
    assert service.is_loaded is True
    assert first.predicted_priority == "high"
    assert second.predicted_priority == "high"
    assert first.confidence is None


def test_priority_calibrated_model_returns_confidence(fake_artifact: Path) -> None:
    service = PriorityPredictorService(model_path=fake_artifact)
    with patch(
        "app.services.ml.priority_predictor.joblib.load",
        return_value=_FakeCalibratedPriorityModel(),
    ):
        result = service.predict("Minor display bug in settings.")
    assert result.predicted_priority == "medium"
    assert result.confidence == 0.72


def test_priority_missing_artifact_returns_503_without_leaking(tmp_path: Path) -> None:
    missing = tmp_path / "missing_priority.joblib"
    service = PriorityPredictorService(model_path=missing)

    with pytest.raises(PriorityModelNotFoundError):
        service.predict("Valid ticket text.")

    test_app = _create_authed_app()
    test_app.dependency_overrides[get_priority_predictor] = lambda: service
    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/priority",
            json={"text": "Valid ticket text."},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Priority prediction model artifact is unavailable."
    )
    assert str(missing) not in response.text


def test_priority_load_error_returns_503_without_leaking(fake_artifact: Path) -> None:
    service = PriorityPredictorService(model_path=fake_artifact)
    with patch(
        "app.services.ml.priority_predictor.joblib.load",
        side_effect=RuntimeError("secret_pickle_error"),
    ):
        with pytest.raises(PriorityModelLoadError):
            service.predict("Valid ticket text.")

        test_app = _create_authed_app()
        test_app.dependency_overrides[get_priority_predictor] = lambda: service
        with TestClient(test_app) as client:
            response = client.post(
                "/api/v1/predictions/priority",
                json={"text": "Valid ticket text."},
            )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Priority prediction model could not be loaded."
    )
    assert "secret_pickle_error" not in response.text


def test_priority_prediction_error_and_unsupported_label_return_500(
    fake_artifact: Path,
) -> None:
    broken_model = MagicMock()
    broken_model.predict.side_effect = RuntimeError("internal_sklearn_secret")
    service = PriorityPredictorService(model_path=fake_artifact)

    test_app = _create_authed_app()
    test_app.dependency_overrides[get_priority_predictor] = lambda: service
    with patch(
        "app.services.ml.priority_predictor.joblib.load",
        return_value=broken_model,
    ):
        with TestClient(test_app) as client:
            response = client.post(
                "/api/v1/predictions/priority",
                json={"text": "Valid ticket text."},
            )

    assert response.status_code == 500
    assert response.json()["detail"] == "Priority prediction failed."
    assert "internal_sklearn_secret" not in response.text

    reset_priority_predictor()
    bad_label_service = PriorityPredictorService(model_path=fake_artifact)
    test_app.dependency_overrides[get_priority_predictor] = lambda: bad_label_service
    with patch(
        "app.services.ml.priority_predictor.joblib.load",
        return_value=_FakeLinearSVCPriority(label="urgent"),
    ):
        with TestClient(test_app) as client:
            bad_res = client.post(
                "/api/v1/predictions/priority",
                json={"text": "Valid ticket text."},
            )
    assert bad_res.status_code == 500
    assert bad_res.json()["detail"] == "Priority prediction failed."


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {},
        {"text": ""},
        {"text": "   \n\t  "},
        {"text": None},
    ],
)
def test_priority_api_rejects_invalid_input(invalid_payload: dict) -> None:
    test_app = _create_authed_app()
    with TestClient(test_app) as client:
        response = client.post("/api/v1/predictions/priority", json=invalid_payload)
    assert response.status_code == 422


def test_all_three_prediction_routes_in_openapi_and_docs() -> None:
    test_app = create_app()
    with TestClient(test_app) as client:
        assert client.get("/docs").status_code == 200
        paths = client.get("/openapi.json").json()["paths"]
        assert "post" in paths["/api/v1/predictions/queue"]
        assert "post" in paths["/api/v1/predictions/sentiment"]
        assert "post" in paths["/api/v1/predictions/priority"]
