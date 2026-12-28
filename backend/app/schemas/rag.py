from pydantic import BaseModel, Field, field_validator


class RAGQueryRequest(BaseModel):
    """Request schema for grounded RAG question answering."""

    query: str = Field(..., min_length=1, max_length=4000)
    top_k: int = Field(default=5, ge=1, le=20)
    similarity_threshold: float | None = Field(default=None, ge=0.0, le=1.0)

    @field_validator("query", mode="before")
    @classmethod
    def validate_query(cls, value: object) -> object:
        if value is None:
            raise ValueError("query cannot be null.")
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("query cannot be empty or whitespace.")
        return cleaned


class RAGSourceResponse(BaseModel):
    """Source attribution entry for a retrieved knowledge chunk."""

    source_type: str
    source_id: int | None = None
    similarity_score: float = Field(..., ge=-1.0, le=1.0)
    excerpt: str


class RAGAnswerResponse(BaseModel):
    """Structured RAG response separating generated answer from source evidence."""

    query: str
    answer: str
    sources: list[RAGSourceResponse] = Field(default_factory=list)
    model_name: str | None = None
    retrieval_count: int = Field(..., ge=0)
    insufficient_context: bool
