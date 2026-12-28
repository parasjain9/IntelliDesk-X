from dataclasses import dataclass
from pathlib import Path
import re
import threading
from typing import Any

import joblib

from app.core.config import get_settings


class ModelNotFoundError(Exception):
    """Raised when the configured model artifact file does not exist."""


class ModelLoadError(Exception):
    """Raised when the serialized model artifact cannot be loaded or validated."""


class PredictionError(Exception):
    """Raised when inference fails for an unexpected model error."""


@dataclass(frozen=True)
class QueuePrediction:
    """Structured result returned by the queue classification service."""

    predicted_queue: str
    model_name: str
    artifact_id: str
    confidence: float | None = None


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class QueueClassifierService:
    """Lazily loads and runs inference on the serialized queue classifier."""

    def __init__(
        self,
        model_path: Path,
        model_name: str = "tfidf_linear_svc_balanced",
    ) -> None:
        self.model_path = Path(model_path)
        self.model_name = model_name
        self.artifact_id = self.model_path.name
        self._model: Any | None = None
        self._load_lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        """Return True if the model artifact has already been loaded."""
        return self._model is not None

    def _load_model(self) -> Any:
        """Load the joblib model once in a thread-safe manner."""
        if self._model is not None:
            return self._model

        with self._load_lock:
            if self._model is not None:
                return self._model

            if not self.model_path.exists() or not self.model_path.is_file():
                raise ModelNotFoundError(
                    f"Model artifact not found at '{self.artifact_id}'."
                )

            try:
                loaded = joblib.load(self.model_path)
            except Exception as exc:
                raise ModelLoadError("Failed to deserialize model artifact.") from exc

            if not hasattr(loaded, "predict") or not callable(loaded.predict):
                raise ModelLoadError("Loaded artifact does not expose a predict method.")

            self._model = loaded
            return self._model

    def _extract_confidence(self, model: Any, text: str) -> float | None:
        """Return a probability confidence score only if predict_proba exists.

        LinearSVC exposes raw decision_function margins, which are NOT
        calibrated probabilities and must never be returned as confidence.
        """
        predict_proba = getattr(model, "predict_proba", None)
        if not callable(predict_proba):
            return None

        probabilities = predict_proba([text])
        score = float(max(probabilities[0]))
        if 0.0 <= score <= 1.0:
            return round(score, 4)
        return None

    def predict(self, text: str) -> QueuePrediction:
        """Predict the support queue for a ticket text string."""
        cleaned = _normalize_text(text)
        if not cleaned:
            raise ValueError("Input text cannot be empty or whitespace.")

        model = self._load_model()

        try:
            predicted = model.predict([cleaned])[0]
            confidence = self._extract_confidence(model, cleaned)
        except Exception as exc:
            raise PredictionError("Queue classification inference failed.") from exc

        return QueuePrediction(
            predicted_queue=str(predicted),
            model_name=self.model_name,
            artifact_id=self.artifact_id,
            confidence=confidence,
        )


_service_instance: QueueClassifierService | None = None
_service_lock = threading.Lock()


def get_queue_classifier() -> QueueClassifierService:
    """FastAPI dependency returning a cached QueueClassifierService instance."""
    global _service_instance
    if _service_instance is not None:
        return _service_instance

    with _service_lock:
        if _service_instance is None:
            settings = get_settings()
            _service_instance = QueueClassifierService(
                model_path=settings.resolved_queue_model_path,
                model_name=settings.queue_model_name,
            )
    return _service_instance


def reset_queue_classifier() -> None:
    """Clear the cached service instance (useful for isolated tests)."""
    global _service_instance
    with _service_lock:
        _service_instance = None
