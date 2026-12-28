from dataclasses import dataclass
from pathlib import Path
import re
import threading
from typing import Any

import joblib

from app.core.config import get_settings

SUPPORTED_PRIORITY_LABELS = ("low", "medium", "high")


class PriorityModelNotFoundError(Exception):
    """Raised when the configured priority model artifact does not exist."""


class PriorityModelLoadError(Exception):
    """Raised when the serialized priority model cannot be loaded or validated."""


class PriorityPredictionError(Exception):
    """Raised when priority inference fails unexpectedly."""


@dataclass(frozen=True)
class PriorityPrediction:
    """Structured result returned by the priority prediction service."""

    predicted_priority: str
    model_name: str
    artifact_id: str
    confidence: float | None = None


def _normalize_text(text: str) -> str:
    """Normalize whitespace consistently with model training."""
    return re.sub(r"\s+", " ", text).strip()


class PriorityPredictorService:
    """Lazily loads and runs inference on the serialized priority classifier."""

    def __init__(
        self,
        model_path: Path,
        model_name: str = "priority_tfidf_linear_svc_balanced",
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
                raise PriorityModelNotFoundError(
                    f"Model artifact not found: '{self.artifact_id}'."
                )

            try:
                loaded = joblib.load(self.model_path)
            except Exception as exc:
                raise PriorityModelLoadError(
                    "Failed to deserialize priority model artifact."
                ) from exc

            if not hasattr(loaded, "predict") or not callable(loaded.predict):
                raise PriorityModelLoadError(
                    "Loaded priority artifact does not expose a predict method."
                )

            self._model = loaded
            return self._model

    def _extract_confidence(self, model: Any, text: str) -> float | None:
        """Return calibrated probability confidence only if predict_proba exists.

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

    def predict(self, text: str) -> PriorityPrediction:
        """Predict ticket priority (low/medium/high) from ticket text."""
        cleaned = _normalize_text(text)
        if not cleaned:
            raise ValueError("Input text cannot be empty or whitespace.")

        model = self._load_model()

        try:
            predicted = str(model.predict([cleaned])[0]).strip().lower()
            if predicted not in SUPPORTED_PRIORITY_LABELS:
                raise ValueError(f"Unsupported predicted priority: '{predicted}'.")
            confidence = self._extract_confidence(model, cleaned)
        except Exception as exc:
            raise PriorityPredictionError(
                "Priority prediction inference failed."
            ) from exc

        return PriorityPrediction(
            predicted_priority=predicted,
            model_name=self.model_name,
            artifact_id=self.artifact_id,
            confidence=confidence,
        )


_service_instance: PriorityPredictorService | None = None
_service_lock = threading.Lock()


def get_priority_predictor() -> PriorityPredictorService:
    """FastAPI dependency returning a cached PriorityPredictorService instance."""
    global _service_instance
    if _service_instance is not None:
        return _service_instance

    with _service_lock:
        if _service_instance is None:
            settings = get_settings()
            _service_instance = PriorityPredictorService(
                model_path=settings.resolved_priority_model_path,
                model_name=settings.priority_model_name,
            )
    return _service_instance


def reset_priority_predictor() -> None:
    """Clear the cached service instance (useful for isolated tests)."""
    global _service_instance
    with _service_lock:
        _service_instance = None
