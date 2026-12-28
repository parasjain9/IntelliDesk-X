from collections.abc import Generator
from unittest.mock import MagicMock, patch

import numpy as np
from pgvector.sqlalchemy import Vector
import pytest
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.database import Base, create_db_engine, create_session_factory
from app.models.incident import Incident
from app.models.knowledge_chunk import EMBEDDING_DIMENSION, KnowledgeChunk
from app.models.ticket import Ticket
from app.services.rag.knowledge_ingestion import (
    PreparedChunk,
    chunk_text,
    generate_embeddings,
    ingest_incident_knowledge,
    ingest_ticket_resolutions,
    persist_chunks,
    reset_embedding_model_cache,
)
from app.services.rag.vector_retriever import (
    distance_to_similarity,
    embed_query,
    similarity_search,
)


class _DeterministicEncoder:
    """Fake SentenceTransformer returning unnormalized 384-d vectors."""

    def __init__(self, dim: int = EMBEDDING_DIMENSION) -> None:
        self.dim = dim
        self.calls: list[list[str]] = []

    def encode(self, texts: list[str], **_kwargs) -> np.ndarray:
        self.calls.append(list(texts))
        rows = []
        for idx, text in enumerate(texts):
            vec = np.zeros(self.dim, dtype=np.float32)
            # Scale intentionally != 1 to verify explicit L2 normalization.
            vec[0] = float(len(text) + 1)
            vec[1] = float(idx + 2)
            rows.append(vec)
        return np.asarray(rows, dtype=np.float32)


@pytest.fixture
def db_factory() -> Generator[sessionmaker[Session], None, None]:
    reset_embedding_model_cache()
    engine = create_db_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    factory = create_session_factory(engine)
    try:
        yield factory
    finally:
        reset_embedding_model_cache()
        engine.dispose()


def test_knowledge_chunk_model_registered_on_base_metadata() -> None:
    assert "knowledge_chunks" in Base.metadata.tables
    table = Base.metadata.tables["knowledge_chunks"]
    assert isinstance(table.c.embedding.type, Vector)
    assert table.c.embedding.type.dim == 384
    assert "metadata" in table.c

    constraint_names = {c.name for c in table.constraints if c.name}
    assert "ck_knowledge_chunks_source_type" in constraint_names
    assert "uq_knowledge_chunks_source_chunk" in constraint_names


def test_chunk_text_behavior_and_validation() -> None:
    assert chunk_text(None) == []
    assert chunk_text("   \n\t  ") == []
    assert chunk_text("Short ticket resolution.") == ["Short ticket resolution."]

    long_text = " ".join(f"word{i}" for i in range(60))
    chunks = chunk_text(long_text, max_chars=80, overlap_chars=15)
    assert len(chunks) > 2
    assert all(0 < len(c) <= 80 for c in chunks)
    # Consecutive chunks overlap smoothly on word boundaries.
    assert any(word in chunks[1] for word in chunks[0].split()[-3:])

    with pytest.raises(ValueError):
        chunk_text("text", max_chars=0)
    with pytest.raises(ValueError):
        chunk_text("text", max_chars=10, overlap_chars=10)


def test_generate_embeddings_dimensions_normalization_and_batching() -> None:
    encoder = _DeterministicEncoder(dim=384)
    texts = [f"Support note {i}" for i in range(5)]

    embeddings = generate_embeddings(
        texts,
        model=encoder,
        expected_dim=384,
        batch_size=2,
    )
    assert embeddings.shape == (5, 384)
    assert embeddings.dtype == np.float32
    assert len(encoder.calls) == 3  # [2, 2, 1]
    norms = np.linalg.norm(embeddings, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)

    bad_encoder = _DeterministicEncoder(dim=128)
    with pytest.raises(ValueError, match="dimension mismatch"):
        generate_embeddings(["Hello"], model=bad_encoder, expected_dim=384)


def test_ingest_ticket_resolutions_metadata_and_idempotency(
    db_factory: sessionmaker[Session],
) -> None:
    encoder = _DeterministicEncoder(dim=384)
    with db_factory() as db:
        t1 = Ticket(
            subject="Duplicate charge",
            description="Charged twice.",
            queue="Billing and Payments",
            priority="high",
            language="en",
            status="resolved",
            resolution="Refund issued for the duplicate transaction.",
        )
        t2 = Ticket(
            subject="Unresolved ticket",
            description="Still waiting for reply.",
            resolution=None,
        )
        t3 = Ticket(
            subject="Blank resolution",
            description="No fix yet.",
            resolution="   ",
        )
        db.add_all([t1, t2, t3])
        db.commit()

        summary_first = ingest_ticket_resolutions(db, model=encoder, batch_size=2)
        assert summary_first.source_type == "ticket_resolution"
        assert summary_first.records_scanned == 3
        assert summary_first.records_skipped_empty == 2
        assert summary_first.chunks_inserted == 1
        assert summary_first.chunks_skipped_duplicate == 0

        stored = db.scalars(select(KnowledgeChunk)).all()
        assert len(stored) == 1
        chunk = stored[0]
        assert chunk.source_type == "ticket_resolution"
        assert chunk.source_id == t1.id
        assert chunk.chunk_index == 0
        assert chunk.chunk_metadata == {
            "ticket_id": t1.id,
            "queue": "Billing and Payments",
            "priority": "high",
            "language": "en",
            "status": "resolved",
        }
        assert "password_hash" not in chunk.chunk_metadata

        # Second ingestion run must skip the existing chunk (idempotent).
        summary_second = ingest_ticket_resolutions(db, model=encoder, batch_size=2)
        assert summary_second.chunks_inserted == 0
        assert summary_second.chunks_skipped_duplicate == 1
        assert len(db.scalars(select(KnowledgeChunk)).all()) == 1


def test_ingest_incident_knowledge_and_duplicate_prevention(
    db_factory: sessionmaker[Session],
) -> None:
    encoder = _DeterministicEncoder(dim=384)
    with db_factory() as db:
        incident = Incident(
            title="Checkout API Latency Spike",
            description="Mitigated by scaling read replicas.",
            status="resolved",
            severity="high",
            cluster_label=2,
        )
        db.add(incident)
        db.commit()

        first = ingest_incident_knowledge(db, model=encoder)
        second = ingest_incident_knowledge(db, model=encoder)

        assert first.chunks_inserted == 1
        assert second.chunks_inserted == 0
        assert second.chunks_skipped_duplicate == 1

        chunk = db.scalars(select(KnowledgeChunk)).one()
        assert chunk.source_type == "incident"
        assert chunk.source_id == incident.id
        assert chunk.chunk_metadata["severity"] == "high"
        assert chunk.chunk_metadata["cluster_label"] == 2


def test_persist_chunks_rollback_on_db_error(
    db_factory: sessionmaker[Session],
) -> None:
    vec = np.zeros(384, dtype=np.float32)
    vec[0] = 1.0
    prepared = [
        PreparedChunk(
            content=f"Doc chunk {i}",
            embedding=vec.tolist(),
            source_type="knowledge_document",
            source_id=100 + i,
            chunk_index=0,
            metadata={"doc": i},
        )
        for i in range(3)
    ]

    with db_factory() as db:
        with patch.object(
            db,
            "commit",
            side_effect=OperationalError("COMMIT", {}, Exception("db_failure")),
        ):
            with pytest.raises(OperationalError):
                persist_chunks(db, prepared, batch_size=2)

    with db_factory() as db:
        assert db.scalars(select(KnowledgeChunk)).all() == []


def test_persist_chunks_rejects_invalid_source_type(
    db_factory: sessionmaker[Session],
) -> None:
    vec = np.zeros(384, dtype=np.float32)
    vec[0] = 1.0
    bad = [
        PreparedChunk(
            content="Invalid source",
            embedding=vec.tolist(),
            source_type="user_password",
            source_id=1,
            chunk_index=0,
            metadata={},
        )
    ]
    with db_factory() as db:
        with pytest.raises(ValueError, match="Unsupported source_type"):
            persist_chunks(db, bad)


def test_distance_to_similarity_conversion() -> None:
    assert distance_to_similarity(0.0) == 1.0
    assert distance_to_similarity(0.25) == 0.75
    assert distance_to_similarity(1.0) == 0.0
    assert distance_to_similarity(2.0) == -1.0


def test_similarity_search_ranking_top_k_threshold_and_empty_kb() -> None:
    encoder = _DeterministicEncoder(dim=384)

    c1 = KnowledgeChunk(
        id=1,
        content="Reset password instructions",
        embedding=[0.0] * 384,
        source_type="knowledge_document",
        source_id=11,
        chunk_index=0,
        chunk_metadata={"topic": "auth"},
    )
    c2 = KnowledgeChunk(
        id=2,
        content="Refund duplicate invoice",
        embedding=[0.0] * 384,
        source_type="ticket_resolution",
        source_id=22,
        chunk_index=0,
        chunk_metadata={"queue": "Billing and Payments"},
    )

    # Mock DB session returning pre-ordered pgvector cosine distances.
    mock_db = MagicMock()
    mock_db.execute.return_value.all.return_value = [(c2, 0.12), (c1, 0.45)]

    results = similarity_search(
        mock_db,
        "How do I refund a duplicate charge?",
        top_k=2,
        similarity_threshold=0.5,
        model=encoder,
    )
    assert len(results) == 2
    assert [r.id for r in results] == [2, 1]
    assert [r.similarity_score for r in results] == [0.88, 0.55]
    assert results[0].source_type == "ticket_resolution"
    assert results[0].source_id == 22
    assert results[0].metadata == {"queue": "Billing and Payments"}

    # Verify SQL statement applied LIMIT and cosine distance threshold (1 - 0.5 = 0.5).
    executed_stmt = mock_db.execute.call_args.args[0]
    compiled_sql = str(executed_stmt.compile())
    assert "LIMIT" in compiled_sql.upper()
    assert "knowledge_chunks.embedding <=>" in compiled_sql or "cosine" in compiled_sql.lower()
    assert 0.5 in executed_stmt.compile().params.values()

    # Empty knowledge base returns empty list cleanly.
    mock_db.execute.return_value.all.return_value = []
    assert similarity_search(mock_db, "Anything", model=encoder) == []


def test_vector_retriever_invalid_inputs() -> None:
    encoder = _DeterministicEncoder(dim=384)
    mock_db = MagicMock()

    with pytest.raises(ValueError):
        embed_query("   ", model=encoder)
    with pytest.raises(ValueError):
        similarity_search(mock_db, "", model=encoder)
    with pytest.raises(ValueError):
        similarity_search(mock_db, "valid query", top_k=0, model=encoder)
    with pytest.raises(ValueError):
        similarity_search(
            mock_db, "valid query", similarity_threshold=-0.1, model=encoder
        )
    with pytest.raises(ValueError):
        similarity_search(
            mock_db, "valid query", similarity_threshold=1.5, model=encoder
        )
