from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_active_user
from app.models.user import User
from app.schemas.rag import RAGAnswerResponse, RAGQueryRequest, RAGSourceResponse
from app.services.rag import rag_service
from app.services.rag.llm_adapter import (
    LLMAuthenticationError,
    LLMConfigurationError,
    LLMProviderError,
    LLMTimeoutError,
    OpenAICompatibleLLMAdapter,
    get_llm_adapter,
)
from app.services.rag.rag_service import RAGRetrievalError

router = APIRouter(prefix="/rag", tags=["RAG"])


@router.post(
    "/ask",
    response_model=RAGAnswerResponse,
    status_code=status.HTTP_200_OK,
)
async def ask_rag(
    payload: RAGQueryRequest,
    _current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    llm_adapter: OpenAICompatibleLLMAdapter = Depends(get_llm_adapter),
) -> RAGAnswerResponse:
    """Answer a support question grounded in retrieved knowledge chunks."""
    try:
        result = await rag_service.generate_answer(
            db,
            payload.query,
            top_k=payload.top_k,
            similarity_threshold=payload.similarity_threshold,
            llm_adapter=llm_adapter,
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid RAG query parameters.",
        ) from None
    except RAGRetrievalError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Knowledge retrieval is currently unavailable.",
        ) from None
    except LLMConfigurationError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM provider is not configured.",
        ) from None
    except LLMTimeoutError:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="LLM provider request timed out.",
        ) from None
    except LLMAuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="LLM provider authentication failed.",
        ) from None
    except LLMProviderError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="LLM provider returned an error or invalid response.",
        ) from None

    return RAGAnswerResponse(
        query=result.query,
        answer=result.answer,
        sources=[
            RAGSourceResponse(
                source_type=src.source_type,
                source_id=src.source_id,
                similarity_score=src.similarity_score,
                excerpt=src.excerpt,
            )
            for src in result.sources
        ],
        model_name=result.model_name,
        retrieval_count=result.retrieval_count,
        insufficient_context=result.insufficient_context,
    )
