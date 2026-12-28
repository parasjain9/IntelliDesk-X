from dataclasses import dataclass
import re
import threading
from typing import Any

from app.core.config import get_settings

DEFAULT_SENTIMENT_MODEL = (
    "lxyuan/distilbert-base-multilingual-cased-sentiments-student"
)
SUPPORTED_SENTIMENT_LABELS = ("positive", "neutral", "negative")


class SentimentModelLoadError(Exception):
    """Raised when the pretrained sentiment model or tokenizer cannot be loaded."""


class SentimentPredictionError(Exception):
    """Raised when sentiment inference fails unexpectedly."""


@dataclass(frozen=True)
class SentimentPrediction:
    """Structured result returned by the sentiment analysis service."""

    predicted_sentiment: str
    probabilities: dict[str, float]
    model_name: str


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _extract_id2label(model: Any) -> dict[int, str]:
    """Read and validate the model's actual id2label mapping."""
    config = getattr(model, "config", None)
    raw_mapping = getattr(config, "id2label", None)
    if not isinstance(raw_mapping, dict) or not raw_mapping:
        raise SentimentModelLoadError(
            "Loaded sentiment model is missing a valid id2label mapping."
        )

    normalized: dict[int, str] = {}
    for raw_idx, raw_label in raw_mapping.items():
        try:
            idx = int(raw_idx)
        except (TypeError, ValueError) as exc:
            raise SentimentModelLoadError(
                "Loaded sentiment model contains a non-integer label index."
            ) from exc
        label = str(raw_label).strip().lower()
        if label not in SUPPORTED_SENTIMENT_LABELS:
            raise SentimentModelLoadError(
                f"Loaded sentiment model exposes unsupported label '{label}'."
            )
        normalized[idx] = label

    missing = set(SUPPORTED_SENTIMENT_LABELS) - set(normalized.values())
    if missing:
        raise SentimentModelLoadError(
            f"Loaded sentiment model is missing label(s): {sorted(missing)}."
        )
    return normalized


class SentimentAnalyzerService:
    """Lazily loads and runs inference with a pretrained Hugging Face model.

    Uses lxyuan/distilbert-base-multilingual-cased-sentiments-student as a
    pretrained model for inference (not fine-tuned on IntelliDesk X data).
    """

    def __init__(self, model_name: str = DEFAULT_SENTIMENT_MODEL) -> None:
        self.model_name = model_name
        self._tokenizer: Any | None = None
        self._model: Any | None = None
        self._torch: Any | None = None
        self._id2label: dict[int, str] | None = None
        self._load_lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        """Return True if the model and tokenizer are already loaded."""
        return self._model is not None and self._tokenizer is not None

    def _load_model(self) -> tuple[Any, Any, Any, dict[int, str]]:
        """Lazily import torch/transformers and load model artifacts once."""
        if (
            self._torch is not None
            and self._tokenizer is not None
            and self._model is not None
            and self._id2label is not None
        ):
            return self._torch, self._tokenizer, self._model, self._id2label

        with self._load_lock:
            if (
                self._torch is not None
                and self._tokenizer is not None
                and self._model is not None
                and self._id2label is not None
            ):
                return self._torch, self._tokenizer, self._model, self._id2label

            try:
                import torch  # noqa: PLC0415
                from transformers import (  # noqa: PLC0415
                    AutoModelForSequenceClassification,
                    AutoTokenizer,
                )

                tokenizer = AutoTokenizer.from_pretrained(self.model_name)
                model = AutoModelForSequenceClassification.from_pretrained(
                    self.model_name
                )
                if hasattr(model, "eval") and callable(model.eval):
                    model.eval()
            except Exception as exc:
                raise SentimentModelLoadError(
                    "Failed to load pretrained sentiment model."
                ) from exc

            id2label = _extract_id2label(model)

            self._torch = torch
            self._tokenizer = tokenizer
            self._model = model
            self._id2label = id2label
            return torch, tokenizer, model, id2label

    def predict(self, text: str) -> SentimentPrediction:
        """Predict sentiment label and softmax probabilities for ticket text."""
        cleaned = _normalize_text(text)
        if not cleaned:
            raise ValueError("Input text cannot be empty or whitespace.")

        torch, tokenizer, model, id2label = self._load_model()

        try:
            inputs = tokenizer(
                cleaned,
                return_tensors="pt",
                truncation=True,
                max_length=512,
            )
            with torch.inference_mode():
                outputs = model(**inputs)
                probs_tensor = torch.softmax(outputs.logits, dim=-1)[0]

            raw_probs = probs_tensor.tolist()
            if len(raw_probs) != len(id2label):
                raise ValueError("Model output size does not match id2label mapping.")

            probabilities: dict[str, float] = {
                id2label[idx]: round(float(score), 6)
                for idx, score in enumerate(raw_probs)
            }
            predicted_sentiment = max(probabilities, key=probabilities.__getitem__)
        except SentimentModelLoadError:
            raise
        except Exception as exc:
            raise SentimentPredictionError(
                "Sentiment analysis inference failed."
            ) from exc

        return SentimentPrediction(
            predicted_sentiment=predicted_sentiment,
            probabilities=probabilities,
            model_name=self.model_name,
        )


_service_instance: SentimentAnalyzerService | None = None
_service_lock = threading.Lock()


def get_sentiment_analyzer() -> SentimentAnalyzerService:
    """FastAPI dependency returning a cached SentimentAnalyzerService instance."""
    global _service_instance
    if _service_instance is not None:
        return _service_instance

    with _service_lock:
        if _service_instance is None:
            settings = get_settings()
            _service_instance = SentimentAnalyzerService(
                model_name=settings.sentiment_model_name
            )
    return _service_instance


def reset_sentiment_analyzer() -> None:
    """Clear the cached service instance (useful for isolated tests)."""
    global _service_instance
    with _service_lock:
        _service_instance = None
