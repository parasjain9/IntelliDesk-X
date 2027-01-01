import hashlib
from pathlib import PurePath
import re
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.knowledge_chunk import KNOWLEDGE_SOURCE_TYPES, KnowledgeChunk
from app.models.knowledge_document import (
    KNOWLEDGE_DOCUMENT_STATUSES,
    KnowledgeDocument,
)
from app.schemas.knowledge import (
    MAX_DOCUMENT_BYTES,
    SUPPORTED_EXTENSIONS,
    KnowledgeDocumentCreate,
)
from app.services.rag import knowledge_ingestion
from app.services.rag.knowledge_ingestion import (
    EmbeddingModelError,
    IngestionSummary,
    PreparedChunk,
)


class KnowledgeDocumentNotFoundError(Exception):
    """Raised when a knowledge document does not exist."""


class DuplicateKnowledgeDocumentError(Exception):
    """Raised when an identical document (matching SHA-256 content hash) exists."""


class InvalidKnowledgeDocumentError(Exception):
    """Raised when uploaded file metadata or text content fails validation."""


_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _escape_like_pattern(raw: str) -> str:
    return raw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def sanitize_filename(raw_filename: str) -> str:
    """Strip directory paths and control characters from an uploaded filename."""
    cleaned = _CONTROL_CHAR_RE.sub("", raw_filename).strip()
    # Handle both POSIX and Windows separators defensively.
    basename = PurePath(cleaned.replace("\\", "/")).name.strip()
    if not basename or basename in {".", ".."}:
        raise InvalidKnowledgeDocumentError("A valid filename is required.")
    if len(basename) > 255:
        raise InvalidKnowledgeDocumentError("Filename must be 255 characters or fewer.")
    ext = PurePath(basename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        allowed = ", ".join(SUPPORTED_EXTENSIONS)
        raise InvalidKnowledgeDocumentError(
            f"Unsupported file extension '{ext or '(none)'}'. Supported formats: {allowed}."
        )
    return basename


def _validate_extension_matches_content_type(filename: str, content_type: str) -> None:
    ext = PurePath(filename).suffix.lower()
    if ext == ".md" and content_type != "text/markdown":
        raise InvalidKnowledgeDocumentError(
            "Markdown (.md) files must use content_type 'text/markdown'."
        )
    if ext == ".txt" and content_type != "text/plain":
        raise InvalidKnowledgeDocumentError(
            "Plain text (.txt) files must use content_type 'text/plain'."
        )


def _compute_content_hash(normalized_content: str) -> str:
    return hashlib.sha256(normalized_content.encode("utf-8")).hexdigest()


def _normalize_document_content(raw_content: str) -> tuple[str, int]:
    cleaned = _CONTROL_CHAR_RE.sub("", raw_content).replace("\r\n", "\n").replace("\r", "\n").strip()
    if not cleaned:
        raise InvalidKnowledgeDocumentError("Document content cannot be empty.")
    encoded_size = len(cleaned.encode("utf-8"))
    if encoded_size > MAX_DOCUMENT_BYTES:
        raise InvalidKnowledgeDocumentError(
            f"Document exceeds maximum allowed size of {MAX_DOCUMENT_BYTES // 1024} KB."
        )
    return cleaned, encoded_size


def _delete_document_chunks(db: Session, document_id: int, *, commit: bool) -> None:
    db.execute(
        delete(KnowledgeChunk).where(
            KnowledgeChunk.source_type == "knowledge_document",
            KnowledgeChunk.source_id == document_id,
        )
    )
    if commit:
        db.commit()


def create_and_ingest_document(
    db: Session,
    payload: KnowledgeDocumentCreate,
    *,
    uploaded_by_id: int | None = None,
    embedding_model: Any | None = None,
) -> KnowledgeDocument:
    """Validate, persist (status=queued), and synchronously ingest a document.

    If chunking, embedding, or vector storage fails, partial chunks are removed
    and the document status is explicitly recorded as 'failed' with a sanitized
    error message (never silently marked 'completed').
    """
    filename = sanitize_filename(payload.filename)
    _validate_extension_matches_content_type(filename, payload.content_type)
    content, file_size_bytes = _normalize_document_content(payload.content)
    content_hash = _compute_content_hash(content)

    existing = db.scalars(
        select(KnowledgeDocument).where(KnowledgeDocument.content_hash == content_hash)
    ).one_or_none()
    if existing is not None:
        raise DuplicateKnowledgeDocumentError(
            f"An identical document already exists (Document #{existing.id}: '{existing.title}')."
        )

    document = KnowledgeDocument(
        title=payload.title.strip(),
        filename=filename,
        content_type=payload.content_type,
        content=content,
        content_hash=content_hash,
        file_size_bytes=file_size_bytes,
        status="queued",
        error_message=None,
        chunk_count=0,
        uploaded_by_id=uploaded_by_id,
    )
    db.add(document)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DuplicateKnowledgeDocumentError(
            "An identical document already exists in the knowledge base."
        ) from None
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(document)

    return ingest_document(db, document.id, embedding_model=embedding_model)


def ingest_document(
    db: Session,
    document_id: int,
    *,
    embedding_model: Any | None = None,
    max_chars: int = 800,
    overlap_chars: int = 100,
) -> KnowledgeDocument:
    """Run (or retry) chunking, embedding, and vector persistence for a document."""
    document = db.get(KnowledgeDocument, document_id)
    if document is None:
        raise KnowledgeDocumentNotFoundError(f"Knowledge document {document_id} not found.")

    document.status = "processing"
    document.error_message = None
    try:
        # Remove any stale or partially written chunks before re-indexing.
        _delete_document_chunks(db, document.id, commit=False)
        document.chunk_count = 0
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    try:
        chunks = knowledge_ingestion.chunk_text(
            document.content,
            max_chars=max_chars,
            overlap_chars=overlap_chars,
        )
        if not chunks:
            raise ValueError("No indexable text remained after normalization.")

        embeddings = knowledge_ingestion.generate_embeddings(
            chunks,
            model=embedding_model,
        )
        metadata: dict[str, Any] = {
            "document_id": document.id,
            "title": document.title,
            "filename": document.filename,
            "content_type": document.content_type,
        }
        prepared = [
            PreparedChunk(
                content=piece,
                embedding=embeddings[idx].tolist(),
                source_type="knowledge_document",
                source_id=document.id,
                chunk_index=idx,
                metadata=metadata,
            )
            for idx, piece in enumerate(chunks)
        ]
        inserted, _skipped = knowledge_ingestion.persist_chunks(db, prepared)

        # Re-fetch fresh instance after persist_chunks commit.
        refreshed = db.get(KnowledgeDocument, document_id)
        assert refreshed is not None
        refreshed.status = "completed"
        refreshed.chunk_count = inserted
        refreshed.error_message = None
        db.commit()
        db.refresh(refreshed)
        return refreshed
    except Exception as exc:
        db.rollback()
        safe_message = _sanitize_ingestion_error(exc)
        try:
            _delete_document_chunks(db, document_id, commit=False)
            failed_doc = db.get(KnowledgeDocument, document_id)
            if failed_doc is not None:
                failed_doc.status = "failed"
                failed_doc.chunk_count = 0
                failed_doc.error_message = safe_message
                db.commit()
                db.refresh(failed_doc)
                return failed_doc
        except SQLAlchemyError:
            db.rollback()
            raise
        raise


def _sanitize_ingestion_error(exc: Exception) -> str:
    """Return a concise, safe error message without leaking paths or secrets."""
    if isinstance(exc, EmbeddingModelError):
        return "Embedding model could not be loaded. Check runtime model availability."
    if isinstance(exc, ValueError):
        return "Document content or embeddings failed validation during ingestion."
    if isinstance(exc, SQLAlchemyError):
        return "Vector storage failed while saving document chunks."
    return "Document ingestion failed due to an internal processing error."


def _apply_document_filters(
    statement,
    *,
    status: str | None = None,
    search: str | None = None,
):
    if status is not None:
        statement = statement.where(KnowledgeDocument.status == status)
    if search is not None:
        cleaned = search.strip()
        if cleaned:
            pattern = f"%{_escape_like_pattern(cleaned)}%"
            statement = statement.where(
                or_(
                    KnowledgeDocument.title.ilike(pattern, escape="\\"),
                    KnowledgeDocument.filename.ilike(pattern, escape="\\"),
                )
            )
    return statement


def list_documents(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    status: str | None = None,
    search: str | None = None,
    sort: str = "newest",
) -> list[KnowledgeDocument]:
    statement = _apply_document_filters(
        select(KnowledgeDocument),
        status=status,
        search=search,
    )

    if sort == "oldest":
        statement = statement.order_by(
            KnowledgeDocument.created_at.asc(),
            KnowledgeDocument.id.asc(),
        )
    elif sort == "title":
        statement = statement.order_by(
            KnowledgeDocument.title.asc(),
            KnowledgeDocument.id.asc(),
        )
    elif sort == "size":
        statement = statement.order_by(
            KnowledgeDocument.file_size_bytes.desc(),
            KnowledgeDocument.id.desc(),
        )
    else:
        statement = statement.order_by(
            KnowledgeDocument.created_at.desc(),
            KnowledgeDocument.id.desc(),
        )

    return list(db.scalars(statement.offset(skip).limit(limit)).all())


def count_documents(
    db: Session,
    *,
    status: str | None = None,
    search: str | None = None,
) -> int:
    statement = _apply_document_filters(
        select(func.count(KnowledgeDocument.id)),
        status=status,
        search=search,
    )
    return int(db.scalar(statement) or 0)


def get_document_with_chunks(
    db: Session,
    document_id: int,
) -> tuple[KnowledgeDocument, list[KnowledgeChunk]] | None:
    document = db.get(KnowledgeDocument, document_id)
    if document is None:
        return None
    chunks = list(
        db.scalars(
            select(KnowledgeChunk)
            .where(
                KnowledgeChunk.source_type == "knowledge_document",
                KnowledgeChunk.source_id == document.id,
            )
            .order_by(KnowledgeChunk.chunk_index.asc())
        ).all()
    )
    return document, chunks


def delete_document(db: Session, document_id: int) -> bool:
    """Delete a knowledge document and all of its associated vector chunks atomically."""
    document = db.get(KnowledgeDocument, document_id)
    if document is None:
        return False

    try:
        _delete_document_chunks(db, document_id, commit=False)
        db.delete(document)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return True


def get_knowledge_summary(db: Session) -> dict[str, Any]:
    """Return real DB counts and runtime configuration metadata (no secrets)."""
    settings = get_settings()

    doc_counts: dict[str, int] = {key: 0 for key in KNOWLEDGE_DOCUMENT_STATUSES}
    doc_total = 0
    for row_status, row_count in db.execute(
        select(KnowledgeDocument.status, func.count(KnowledgeDocument.id)).group_by(
            KnowledgeDocument.status
        )
    ).all():
        numeric = int(row_count)
        doc_total += numeric
        if row_status in doc_counts:
            doc_counts[row_status] = numeric

    chunk_counts: dict[str, int] = {key: 0 for key in KNOWLEDGE_SOURCE_TYPES}
    chunk_total = 0
    for row_type, row_count in db.execute(
        select(KnowledgeChunk.source_type, func.count(KnowledgeChunk.id)).group_by(
            KnowledgeChunk.source_type
        )
    ).all():
        numeric = int(row_count)
        chunk_total += numeric
        if row_type in chunk_counts:
            chunk_counts[row_type] = numeric

    llm_configured = bool((settings.llm_api_key or "").strip())

    return {
        "documents": {
            "total": doc_total,
            **doc_counts,
        },
        "chunks": {
            "total": chunk_total,
            **chunk_counts,
        },
        "embedding_model": settings.rag_embedding_model_name,
        "embedding_dim": settings.rag_embedding_dim,
        "llm_configured": llm_configured,
        "max_file_size_bytes": MAX_DOCUMENT_BYTES,
        "supported_extensions": list(SUPPORTED_EXTENSIONS),
    }


def sync_existing_source(
    db: Session,
    source_type: str,
    *,
    embedding_model: Any | None = None,
) -> IngestionSummary:
    """Reuse existing ticket/incident ingestion pipelines for Knowledge Base sync."""
    if source_type == "ticket_resolution":
        return knowledge_ingestion.ingest_ticket_resolutions(
            db, model=embedding_model
        )
    if source_type == "incident":
        return knowledge_ingestion.ingest_incident_knowledge(
            db, model=embedding_model
        )
    raise ValueError(f"Unsupported sync source_type: '{source_type}'.")
