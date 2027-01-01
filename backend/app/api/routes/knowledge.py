from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import user_rate_limit
from app.core.security import require_role
from app.models.user import User
from app.schemas.knowledge import (
    KnowledgeChunkPreview,
    KnowledgeDocumentCreate,
    KnowledgeDocumentDetailResponse,
    KnowledgeDocumentResponse,
    KnowledgeDocumentSort,
    KnowledgeDocumentStatus,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    KnowledgeSearchResultItem,
    KnowledgeSummaryResponse,
    KnowledgeSyncResponse,
    KnowledgeSyncSource,
)
from app.services.rag import knowledge_document_service, vector_retriever
from app.services.rag.knowledge_document_service import (
    DuplicateKnowledgeDocumentError,
    InvalidKnowledgeDocumentError,
    KnowledgeDocumentNotFoundError,
)
from app.services.rag.knowledge_ingestion import EmbeddingModelError

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base"])

_DATABASE_ERROR_DETAIL = "A database error occurred while processing the request."

_limit_search = user_rate_limit(
    "knowledge_search",
    "rate_limit_rag_max_requests",
    "rate_limit_rag_window_seconds",
    allowed_roles=("agent", "admin"),
)


@router.get(
    "/summary",
    response_model=KnowledgeSummaryResponse,
    status_code=status.HTTP_200_OK,
)
def get_knowledge_summary(
    _current_user: User = Depends(require_role("agent", "admin")),
    db: Session = Depends(get_db),
) -> KnowledgeSummaryResponse:
    """Return real DB-backed knowledge base statistics and runtime metadata."""
    try:
        return KnowledgeSummaryResponse(
            **knowledge_document_service.get_knowledge_summary(db)
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.get(
    "/documents",
    response_model=list[KnowledgeDocumentResponse],
    status_code=status.HTTP_200_OK,
)
def list_knowledge_documents(
    response: Response,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    status_filter: KnowledgeDocumentStatus | None = Query(
        default=None,
        alias="status",
    ),
    sort: KnowledgeDocumentSort = Query(default="newest"),
    search: str | None = Query(default=None, alias="q", max_length=200),
    _current_user: User = Depends(require_role("agent", "admin")),
    db: Session = Depends(get_db),
) -> list[KnowledgeDocumentResponse]:
    """List knowledge documents with search, status filter, sorting, and pagination."""
    try:
        total = knowledge_document_service.count_documents(
            db,
            status=status_filter,
            search=search,
        )
        response.headers["X-Total-Count"] = str(total)
        return knowledge_document_service.list_documents(
            db,
            skip=skip,
            limit=limit,
            status=status_filter,
            search=search,
            sort=sort,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.get(
    "/documents/{document_id}",
    response_model=KnowledgeDocumentDetailResponse,
    status_code=status.HTTP_200_OK,
)
def get_knowledge_document(
    document_id: int,
    _current_user: User = Depends(require_role("agent", "admin")),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentDetailResponse:
    """Return full metadata, text content, and indexed chunks for a document."""
    try:
        result = knowledge_document_service.get_document_with_chunks(db, document_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge document {document_id} not found.",
        )
    document, chunks = result
    return KnowledgeDocumentDetailResponse(
        id=document.id,
        title=document.title,
        filename=document.filename,
        content_type=document.content_type,
        file_size_bytes=document.file_size_bytes,
        status=document.status,
        error_message=document.error_message,
        chunk_count=document.chunk_count,
        uploaded_by_id=document.uploaded_by_id,
        created_at=document.created_at,
        updated_at=document.updated_at,
        content=document.content,
        chunks=[KnowledgeChunkPreview.model_validate(chunk) for chunk in chunks],
    )


@router.post(
    "/documents",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_knowledge_document(
    payload: KnowledgeDocumentCreate,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentResponse:
    """Upload and ingest a UTF-8 plain text or Markdown document (admin only)."""
    try:
        return knowledge_document_service.create_and_ingest_document(
            db,
            payload,
            uploaded_by_id=current_user.id,
        )
    except InvalidKnowledgeDocumentError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from None
    except DuplicateKnowledgeDocumentError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.post(
    "/documents/{document_id}/ingest",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_200_OK,
)
def retry_knowledge_document_ingestion(
    document_id: int,
    _current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentResponse:
    """Retry (or re-run) chunking, embedding, and vector storage for a document."""
    try:
        return knowledge_document_service.ingest_document(db, document_id)
    except KnowledgeDocumentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_knowledge_document(
    document_id: int,
    _current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Response:
    """Delete a knowledge document and all associated pgvector chunks (admin only)."""
    try:
        deleted = knowledge_document_service.delete_document(db, document_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Knowledge document {document_id} not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/search",
    response_model=KnowledgeSearchResponse,
    status_code=status.HTTP_200_OK,
)
def search_knowledge_chunks(
    payload: KnowledgeSearchRequest,
    _current_user: User = Depends(_limit_search),
    db: Session = Depends(get_db),
) -> KnowledgeSearchResponse:
    """Search knowledge chunks directly via pgvector cosine similarity."""
    try:
        results = vector_retriever.similarity_search(
            db,
            payload.query,
            top_k=payload.top_k,
            similarity_threshold=payload.similarity_threshold,
            source_types=payload.source_types,
        )
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid knowledge search parameters.",
        ) from None
    except EmbeddingModelError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Embedding model is currently unavailable.",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Knowledge retrieval is currently unavailable.",
        ) from None

    return KnowledgeSearchResponse(
        query=payload.query,
        result_count=len(results),
        results=[
            KnowledgeSearchResultItem(
                id=item.id,
                source_type=item.source_type,
                source_id=item.source_id,
                chunk_index=item.chunk_index,
                similarity_score=item.similarity_score,
                content=item.content,
                metadata=item.metadata,
            )
            for item in results
        ],
    )


@router.post(
    "/sync/{source_type}",
    response_model=KnowledgeSyncResponse,
    status_code=status.HTTP_200_OK,
)
def sync_knowledge_source(
    source_type: KnowledgeSyncSource,
    _current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> KnowledgeSyncResponse:
    """Run existing idempotent ingestion for ticket resolutions or incidents."""
    try:
        summary = knowledge_document_service.sync_existing_source(db, source_type)
    except EmbeddingModelError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Embedding model is currently unavailable.",
        ) from None
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unsupported knowledge sync source.",
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    return KnowledgeSyncResponse(
        source_type=source_type,
        records_scanned=summary.records_scanned,
        chunks_prepared=summary.chunks_prepared,
        chunks_inserted=summary.chunks_inserted,
        chunks_skipped_duplicate=summary.chunks_skipped_duplicate,
        records_skipped_empty=summary.records_skipped_empty,
    )
