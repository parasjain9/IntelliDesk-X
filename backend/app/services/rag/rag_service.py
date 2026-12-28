from dataclasses import dataclass

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.services.rag import vector_retriever
from app.services.rag.llm_adapter import OpenAICompatibleLLMAdapter, get_llm_adapter
from app.services.rag.prompts import (
    INSUFFICIENT_CONTEXT_ANSWER,
    RAG_SYSTEM_PROMPT,
    build_excerpt,
    build_user_prompt,
)


class RAGRetrievalError(Exception):
    """Raised when vector retrieval fails during RAG generation."""


@dataclass(frozen=True)
class RAGSource:
    """Retrieved source reference attached to a generated RAG answer."""

    source_type: str
    source_id: int | None
    similarity_score: float
    excerpt: str


@dataclass(frozen=True)
class RAGResult:
    """Structured output returned by the RAG orchestration service."""

    query: str
    answer: str
    sources: list[RAGSource]
    model_name: str | None
    retrieval_count: int
    insufficient_context: bool


async def generate_answer(
    db: Session,
    query: str,
    *,
    top_k: int | None = None,
    similarity_threshold: float | None = None,
    llm_adapter: OpenAICompatibleLLMAdapter | None = None,
) -> RAGResult:
    """Retrieve relevant knowledge chunks and generate a grounded answer.

    Generated answers are never stored automatically as verified resolutions.
    If no sufficiently similar context is retrieved, returns an
    insufficient-context response WITHOUT calling the LLM provider.
    """
    cleaned_query = " ".join(query.split()).strip()
    if not cleaned_query:
        raise ValueError("Query text cannot be empty or whitespace.")

    settings = get_settings()
    k = top_k if top_k is not None else settings.rag_default_top_k
    threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else settings.rag_default_similarity_threshold
    )

    if k < 1:
        raise ValueError("top_k must be at least 1.")
    if not (0.0 <= threshold <= 1.0):
        raise ValueError("similarity_threshold must be between 0.0 and 1.0.")

    try:
        retrieved_chunks = vector_retriever.similarity_search(
            db,
            cleaned_query,
            top_k=k,
            similarity_threshold=threshold,
        )
    except ValueError:
        raise
    except SQLAlchemyError as exc:
        raise RAGRetrievalError("Knowledge base query failed.") from exc
    except Exception as exc:
        raise RAGRetrievalError("Knowledge retrieval failed.") from exc

    if not retrieved_chunks:
        return RAGResult(
            query=cleaned_query,
            answer=INSUFFICIENT_CONTEXT_ANSWER,
            sources=[],
            model_name=None,
            retrieval_count=0,
            insufficient_context=True,
        )

    sources = [
        RAGSource(
            source_type=chunk.source_type,
            source_id=chunk.source_id,
            similarity_score=chunk.similarity_score,
            excerpt=build_excerpt(chunk.content),
        )
        for chunk in retrieved_chunks
    ]

    adapter = llm_adapter if llm_adapter is not None else get_llm_adapter()
    user_prompt = build_user_prompt(cleaned_query, retrieved_chunks)
    answer = await adapter.generate_response(
        system_prompt=RAG_SYSTEM_PROMPT,
        user_prompt=user_prompt,
    )

    return RAGResult(
        query=cleaned_query,
        answer=answer,
        sources=sources,
        model_name=adapter.model_name,
        retrieval_count=len(sources),
        insufficient_context=False,
    )
