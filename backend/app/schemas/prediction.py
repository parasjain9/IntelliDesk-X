from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

SentimentLabel = Literal["positive", "neutral", "negative"]
PredictedPriorityLabel = Literal["low", "medium", "high"]
_REQUIRED_SENTIMENT_LABELS = ("positive", "neutral", "negative")


def _validate_non_empty_text(value: object) -> object:
    if value is None:
        raise ValueError("text cannot be null.")
    if not isinstance(value, str):
        return value
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("text cannot be empty or whitespace.")
    return cleaned


class QueuePredictionRequest(BaseModel):
    """Request schema for ticket queue classification."""

    text: str = Field(..., min_length=1, max_length=20000)

    @field_validator("text", mode="before")
    @classmethod
    def validate_text(cls, value: object) -> object:
        return _validate_non_empty_text(value)


class QueuePredictionResponse(BaseModel):
    """Response schema for ticket queue classification.

    confidence is omitted/null unless the underlying model exposes a valid
    probability estimate (raw LinearSVC decision scores are never returned).
    """

    predicted_queue: str
    model_name: str
    artifact_id: str
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class SentimentPredictionRequest(BaseModel):
    """Request schema for multilingual ticket sentiment analysis."""

    text: str = Field(..., min_length=1, max_length=20000)

    @field_validator("text", mode="before")
    @classmethod
    def validate_text(cls, value: object) -> object:
        return _validate_non_empty_text(value)


class SentimentPredictionResponse(BaseModel):
    """Response schema for pretrained multilingual sentiment analysis."""

    predicted_sentiment: SentimentLabel
    probabilities: dict[SentimentLabel, float]
    model_name: str

    @field_validator("probabilities")
    @classmethod
    def validate_probabilities(
        cls,
        value: dict[SentimentLabel, float],
    ) -> dict[SentimentLabel, float]:
        missing = [label for label in _REQUIRED_SENTIMENT_LABELS if label not in value]
        if missing:
            raise ValueError(f"probabilities missing label(s): {missing}")

        for label, score in value.items():
            if not (0.0 <= score <= 1.0):
                raise ValueError(f"probability for '{label}' must be within [0, 1].")

        total = sum(value.values())
        if abs(total - 1.0) > 0.01:
            raise ValueError(f"probabilities must sum to approximately 1.0 (got {total}).")
        return value

    @model_validator(mode="after")
    def validate_predicted_matches_probabilities(self) -> "SentimentPredictionResponse":
        max_prob = max(self.probabilities.values())
        if self.probabilities[self.predicted_sentiment] < max_prob - 1e-6:
            raise ValueError(
                "predicted_sentiment must match the highest-probability label."
            )
        return self


class PriorityPredictionRequest(BaseModel):
    """Request schema for ticket priority prediction."""

    text: str = Field(..., min_length=1, max_length=20000)

    @field_validator("text", mode="before")
    @classmethod
    def validate_text(cls, value: object) -> object:
        return _validate_non_empty_text(value)


class PriorityPredictionResponse(BaseModel):
    """Response schema for ticket priority prediction.

    The trained dataset contains low, medium, and high labels (no urgent class).
    confidence is null unless the model exposes calibrated probabilities.
    """

    predicted_priority: PredictedPriorityLabel
    model_name: str
    artifact_id: str
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class SimilarTicketRequest(BaseModel):
    """Request schema for semantic similar-ticket retrieval."""

    text: str = Field(..., min_length=1, max_length=20000)
    top_k: int = Field(default=5, ge=1, le=20)
    similarity_threshold: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("text", mode="before")
    @classmethod
    def validate_text(cls, value: object) -> object:
        return _validate_non_empty_text(value)


class SimilarTicketItem(BaseModel):
    """Single retrieved historical ticket match (no private user details)."""

    record_id: int
    subject: str | None = None
    body: str | None = None
    similarity_score: float = Field(..., ge=-1.0, le=1.0)
    queue: str | None = None
    priority: str | None = None
    language: str | None = None
    resolution: str | None = None


class SimilarTicketResponse(BaseModel):
    """Response schema for semantic similar-ticket retrieval."""

    query: str
    results: list[SimilarTicketItem]
    model_name: str
    top_k: int
    similarity_threshold: float
    total_results: int
