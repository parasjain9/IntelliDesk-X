from contextlib import contextmanager
import math
import sys
import types
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.core.security import get_current_active_user
from app.main import create_app
from app.models.user import User
from app.services.ml.sentiment_analyzer import (
    DEFAULT_SENTIMENT_MODEL,
    SentimentAnalyzerService,
    SentimentModelLoadError,
    get_sentiment_analyzer,
    reset_sentiment_analyzer,
)


class _FakeTensor:
    def __init__(self, values: list[float] | list[list[float]]) -> None:
        self._values = values

    def __getitem__(self, idx: int) -> "_FakeTensor":
        return _FakeTensor(self._values[idx])  # type: ignore[arg-type]

    def tolist(self) -> list[float] | list[list[float]]:
        return self._values


def _make_fake_torch() -> tuple[types.ModuleType, dict[str, int]]:
    """Build a lightweight fake torch module with real softmax + inference_mode."""
    state = {"inference_mode_calls": 0}
    fake_torch = types.ModuleType("torch")

    @contextmanager
    def _inference_mode():
        state["inference_mode_calls"] += 1
        yield

    def _softmax(logits: _FakeTensor, dim: int = -1) -> _FakeTensor:
        assert dim == -1
        row = logits._values[0]
        assert isinstance(row, list)
        max_val = max(row)
        exps = [math.exp(v - max_val) for v in row]
        total = sum(exps)
        return _FakeTensor([[e / total for e in exps]])

    fake_torch.inference_mode = _inference_mode  # type: ignore[attr-defined]
    fake_torch.softmax = _softmax  # type: ignore[attr-defined]
    return fake_torch, state


def _install_fake_ml_modules(
    monkeypatch: pytest.MonkeyPatch,
    *,
    logits: list[float],
    id2label: dict[int, str],
    load_error: Exception | None = None,
) -> tuple[dict[str, int], MagicMock, MagicMock]:
    fake_torch, state = _make_fake_torch()
    fake_transformers = types.ModuleType("transformers")

    class _FakeModel:
        def __init__(self) -> None:
            self.config = SimpleNamespace(id2label=id2label)
            self.eval_called = False

        def eval(self) -> None:
            self.eval_called = True

        def __call__(self, **_kwargs) -> SimpleNamespace:
            return SimpleNamespace(logits=_FakeTensor([logits]))

    fake_tokenizer = MagicMock(
        return_value={"input_ids": [[101, 200, 102]], "attention_mask": [[1, 1, 1]]}
    )

    if load_error is not None:
        tokenizer_loader = MagicMock(side_effect=load_error)
        model_loader = MagicMock(side_effect=load_error)
    else:
        tokenizer_loader = MagicMock(return_value=fake_tokenizer)
        model_loader = MagicMock(return_value=_FakeModel())

    fake_transformers.AutoTokenizer = SimpleNamespace(  # type: ignore[attr-defined]
        from_pretrained=tokenizer_loader
    )
    fake_transformers.AutoModelForSequenceClassification = SimpleNamespace(  # type: ignore[attr-defined]
        from_pretrained=model_loader
    )

    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)
    return state, tokenizer_loader, model_loader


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


@pytest.fixture(autouse=True)
def _reset_cached_analyzer() -> None:
    reset_sentiment_analyzer()
    yield
    reset_sentiment_analyzer()


@pytest.mark.parametrize(
    ("expected_label", "logits", "id2label"),
    [
        # Intentionally non-alphabetical / shuffled id2label indices to prove
        # the service uses model.config.id2label instead of hardcoded indices.
        (
            "positive",
            [4.0, 0.2, -1.0],
            {0: "positive", 1: "neutral", 2: "negative"},
        ),
        (
            "neutral",
            [-0.5, 3.8, 0.1],
            {0: "negative", 1: "neutral", 2: "positive"},
        ),
        (
            "negative",
            [-1.2, 0.0, 4.5],
            {0: "positive", 1: "neutral", 2: "negative"},
        ),
    ],
)
def test_sentiment_predictions_and_valid_probabilities(
    monkeypatch: pytest.MonkeyPatch,
    expected_label: str,
    logits: list[float],
    id2label: dict[int, str],
) -> None:
    state, _, _ = _install_fake_ml_modules(
        monkeypatch, logits=logits, id2label=id2label
    )
    service = SentimentAnalyzerService(model_name=DEFAULT_SENTIMENT_MODEL)
    test_app = _create_authed_app()
    test_app.dependency_overrides[get_sentiment_analyzer] = lambda: service

    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/sentiment",
            json={"text": "Support ticket feedback text."},
        )

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {"predicted_sentiment", "probabilities", "model_name"}
    assert body["predicted_sentiment"] == expected_label
    assert body["model_name"] == DEFAULT_SENTIMENT_MODEL

    probs = body["probabilities"]
    assert set(probs.keys()) == {"positive", "neutral", "negative"}
    assert all(0.0 <= value <= 1.0 for value in probs.values())
    assert abs(sum(probs.values()) - 1.0) < 1e-4
    assert probs[expected_label] == max(probs.values())
    assert state["inference_mode_calls"] == 1


def test_lazy_loading_loads_model_and_tokenizer_only_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, tokenizer_loader, model_loader = _install_fake_ml_modules(
        monkeypatch,
        logits=[3.0, 0.5, -1.0],
        id2label={0: "positive", 1: "neutral", 2: "negative"},
    )
    service = SentimentAnalyzerService()
    assert service.is_loaded is False
    assert tokenizer_loader.call_count == 0
    assert model_loader.call_count == 0

    first = service.predict("Great support experience!")
    second = service.predict("Still satisfied with the response.")

    assert service.is_loaded is True
    assert tokenizer_loader.call_count == 1
    assert model_loader.call_count == 1
    assert state["inference_mode_calls"] == 2
    assert first.predicted_sentiment == "positive"
    assert second.predicted_sentiment == "positive"


def test_sentiment_model_load_failure_returns_503_without_leaking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install_fake_ml_modules(
        monkeypatch,
        logits=[0.0, 0.0, 0.0],
        id2label={0: "positive", 1: "neutral", 2: "negative"},
        load_error=RuntimeError("secret_huggingface_token_error"),
    )
    service = SentimentAnalyzerService()

    with pytest.raises(SentimentModelLoadError):
        service.predict("Any ticket text.")

    test_app = _create_authed_app()
    test_app.dependency_overrides[get_sentiment_analyzer] = lambda: service
    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/sentiment",
            json={"text": "Any ticket text."},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Sentiment analysis model could not be loaded."
    )
    assert "secret_huggingface_token_error" not in response.text


def test_sentiment_inference_failure_returns_500_without_leaking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_torch, _ = _make_fake_torch()
    fake_transformers = types.ModuleType("transformers")

    class _BrokenModel:
        config = SimpleNamespace(id2label={0: "positive", 1: "neutral", 2: "negative"})

        def eval(self) -> None:
            pass

        def __call__(self, **_kwargs):
            raise RuntimeError("secret_cuda_oom_trace")

    fake_transformers.AutoTokenizer = SimpleNamespace(  # type: ignore[attr-defined]
        from_pretrained=MagicMock(return_value=MagicMock(return_value={}))
    )
    fake_transformers.AutoModelForSequenceClassification = SimpleNamespace(  # type: ignore[attr-defined]
        from_pretrained=MagicMock(return_value=_BrokenModel())
    )
    monkeypatch.setitem(sys.modules, "torch", fake_torch)
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)

    service = SentimentAnalyzerService()
    test_app = _create_authed_app()
    test_app.dependency_overrides[get_sentiment_analyzer] = lambda: service

    with TestClient(test_app) as client:
        response = client.post(
            "/api/v1/predictions/sentiment",
            json={"text": "Valid ticket text."},
        )

    assert response.status_code == 500
    assert response.json()["detail"] == "Sentiment prediction failed."
    assert "secret_cuda_oom_trace" not in response.text


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {},
        {"text": ""},
        {"text": "   \n\t  "},
        {"text": None},
    ],
)
def test_sentiment_api_rejects_empty_text(invalid_payload: dict) -> None:
    test_app = _create_authed_app()
    with TestClient(test_app) as client:
        response = client.post("/api/v1/predictions/sentiment", json=invalid_payload)
    assert response.status_code == 422


def test_both_prediction_routes_present_in_openapi_and_docs() -> None:
    test_app = create_app()
    with TestClient(test_app) as client:
        assert client.get("/docs").status_code == 200
        paths = client.get("/openapi.json").json()["paths"]
        assert "post" in paths["/api/v1/predictions/queue"]
        assert "post" in paths["/api/v1/predictions/sentiment"]
