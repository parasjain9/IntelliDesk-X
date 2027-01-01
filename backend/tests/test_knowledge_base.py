from collections.abc import Generator
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.core.security import get_current_active_user
from app.main import create_app
from app.models.incident import Incident
from app.models.knowledge_chunk import EMBEDDING_DIMENSION, KnowledgeChunk
from app.models.knowledge_document import KnowledgeDocument
from app.models.ticket import Ticket
from app.models.user import User
from app.services.rag.knowledge_ingestion import EmbeddingModelError
from app.services.rag.vector_retriever import RetrievedKnowledgeChunk


class _DeterministicEncoder:
    def encode(self, texts: list[str], **_kwargs) -> np.ndarray:
        rows = []
        for idx, text in enumerate(texts):
            vec = np.zeros(EMBEDDING_DIMENSION, dtype=np.float32)
            vec[0] = float(len(text) + 1)
            vec[1] = float(idx + 3)
            rows.append(vec)
        return np.asarray(rows, dtype=np.float32)


@pytest.fixture
def env() -> Generator[tuple[TestClient, sessionmaker[Session], dict[str, User]], None, None]:
    engine = create_db_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)

    with session_factory() as seed:
        admin = User(
            full_name="KB Admin",
            email="kb-admin@example.com",
            role="admin",
            is_active=True,
        )
        agent = User(
            full_name="KB Agent",
            email="kb-agent@example.com",
            role="agent",
            is_active=True,
        )
        customer = User(
            full_name="KB Customer",
            email="kb-customer@example.com",
            role="customer",
            is_active=True,
        )
        seed.add_all([admin, agent, customer])
        seed.commit()
        for u in (admin, agent, customer):
            seed.refresh(u)

    def _override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db
    test_app.dependency_overrides[get_current_active_user] = lambda: admin

    with TestClient(test_app) as client:
        yield client, session_factory, {"admin": admin, "agent": agent, "customer": customer}

    test_app.dependency_overrides.clear()
    engine.dispose()


def _sample_upload_payload(**overrides) -> dict:
    payload = {
        "title": "SSO Troubleshooting Guide",
        "filename": "sso-guide.md",
        "content_type": "text/markdown",
        "content": "# SSO Guide\nVerify IdP certificate expiry and ACS callback URL.",
    }
    payload.update(overrides)
    return payload


def test_upload_ingest_detail_and_delete_cleanup(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, session_factory, _users = env
    encoder = _DeterministicEncoder()

    with patch(
        "app.services.rag.knowledge_ingestion.get_embedding_model",
        return_value=encoder,
    ):
        upload = client.post(
            "/api/v1/knowledge/documents",
            json=_sample_upload_payload(filename="../../nested/sso-guide.md"),
        )

    assert upload.status_code == 201
    doc = upload.json()
    assert doc["status"] == "completed"
    assert doc["filename"] == "sso-guide.md"  # path traversal stripped
    assert doc["chunk_count"] == 1
    assert doc["error_message"] is None

    # Detail returns full content + chunk preview
    detail = client.get(f"/api/v1/knowledge/documents/{doc['id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert "ACS callback URL" in body["content"]
    assert len(body["chunks"]) == 1
    assert body["chunks"][0]["chunk_index"] == 0

    # Add an unrelated ticket_resolution chunk to verify delete only cleans target doc
    with session_factory() as db:
        unrelated = KnowledgeChunk(
            content="Unrelated resolution note.",
            embedding=[0.0] * EMBEDDING_DIMENSION,
            source_type="ticket_resolution",
            source_id=999,
            chunk_index=0,
            chunk_metadata={},
        )
        db.add(unrelated)
        db.commit()

    # Delete removes doc and its chunks, preserves unrelated chunk
    deleted = client.delete(f"/api/v1/knowledge/documents/{doc['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/knowledge/documents/{doc['id']}").status_code == 404

    with session_factory() as db:
        remaining = db.scalars(select(KnowledgeChunk)).all()
        assert len(remaining) == 1
        assert remaining[0].source_type == "ticket_resolution"
        assert db.scalars(select(KnowledgeDocument)).all() == []


def test_upload_validation_and_duplicate_rejection(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, _sf, _users = env

    # Unsupported extension
    bad_ext = client.post(
        "/api/v1/knowledge/documents",
        json=_sample_upload_payload(filename="secret.pdf", content_type="text/plain"),
    )
    assert bad_ext.status_code == 422

    # Extension / content_type mismatch
    mismatch = client.post(
        "/api/v1/knowledge/documents",
        json=_sample_upload_payload(filename="guide.md", content_type="text/plain"),
    )
    assert mismatch.status_code == 422

    # Oversized document (> 1 MiB)
    too_big = client.post(
        "/api/v1/knowledge/documents",
        json=_sample_upload_payload(content="a" * (1_048_576 + 10)),
    )
    assert too_big.status_code == 422

    # Blank content
    blank = client.post(
        "/api/v1/knowledge/documents",
        json=_sample_upload_payload(content="   \n\t  "),
    )
    assert blank.status_code == 422

    # Duplicate content rejected with 409
    with patch(
        "app.services.rag.knowledge_ingestion.get_embedding_model",
        return_value=_DeterministicEncoder(),
    ):
        first = client.post("/api/v1/knowledge/documents", json=_sample_upload_payload())
        second = client.post(
            "/api/v1/knowledge/documents",
            json=_sample_upload_payload(title="Duplicate Copy", filename="copy.md"),
        )
    assert first.status_code == 201
    assert second.status_code == 409


def test_ingestion_failure_records_failed_status_and_retry_recovers(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, session_factory, _users = env

    # Failure during embedding model load must NOT mark completed or leak secret path
    with patch(
        "app.services.rag.knowledge_ingestion.get_embedding_model",
        side_effect=EmbeddingModelError("Failed loading /secret/internal/model/path"),
    ):
        res = client.post("/api/v1/knowledge/documents", json=_sample_upload_payload())

    assert res.status_code == 201
    failed = res.json()
    assert failed["status"] == "failed"
    assert failed["chunk_count"] == 0
    assert failed["error_message"] is not None
    assert "/secret/internal" not in failed["error_message"]

    with session_factory() as db:
        assert db.scalars(select(KnowledgeChunk)).all() == []

    # Retry succeeds and indexes chunks
    with patch(
        "app.services.rag.knowledge_ingestion.get_embedding_model",
        return_value=_DeterministicEncoder(),
    ):
        retry = client.post(f"/api/v1/knowledge/documents/{failed['id']}/ingest")

    assert retry.status_code == 200
    recovered = retry.json()
    assert recovered["status"] == "completed"
    assert recovered["chunk_count"] == 1
    assert recovered["error_message"] is None


def test_persist_failure_cleans_partial_chunks_and_marks_failed(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, session_factory, _users = env

    with (
        patch(
            "app.services.rag.knowledge_ingestion.get_embedding_model",
            return_value=_DeterministicEncoder(),
        ),
        patch(
            "app.services.rag.knowledge_ingestion.persist_chunks",
            side_effect=OperationalError("INSERT", {}, Exception("disk_full_secret")),
        ),
    ):
        res = client.post("/api/v1/knowledge/documents", json=_sample_upload_payload())

    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "failed"
    assert body["chunk_count"] == 0
    assert "disk_full_secret" not in (body["error_message"] or "")
    with session_factory() as db:
        assert db.scalars(select(KnowledgeChunk)).all() == []


def test_list_search_filter_sort_and_summary(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _sf, _users = env
    monkeypatch.setenv("LLM_API_KEY", "sk-never-return-this")
    get_settings.cache_clear()
    try:
        with patch(
            "app.services.rag.knowledge_ingestion.get_embedding_model",
            return_value=_DeterministicEncoder(),
        ):
            client.post(
                "/api/v1/knowledge/documents",
                json=_sample_upload_payload(
                    title="Alpha Billing FAQ",
                    filename="billing.txt",
                    content_type="text/plain",
                    content="Refund policy details for annual billing plans.",
                ),
            )
            client.post(
                "/api/v1/knowledge/documents",
                json=_sample_upload_payload(
                    title="Beta 100% Uptime Runbook",
                    filename="runbook.md",
                    content_type="text/markdown",
                    content="How to handle traffic spikes cleanly.",
                ),
            )

        with patch(
            "app.services.rag.knowledge_ingestion.get_embedding_model",
            side_effect=EmbeddingModelError("offline"),
        ):
            client.post(
                "/api/v1/knowledge/documents",
                json=_sample_upload_payload(
                    title="Gamma Failed Doc",
                    filename="gamma.txt",
                    content_type="text/plain",
                    content="Pending embedding retry.",
                ),
            )

        listed = client.get(
            "/api/v1/knowledge/documents",
            params={"q": "100%", "status": "completed"},
        )
        assert listed.status_code == 200
        assert listed.headers["X-Total-Count"] == "1"
        assert [d["title"] for d in listed.json()] == ["Beta 100% Uptime Runbook"]

        sorted_title = client.get(
            "/api/v1/knowledge/documents",
            params={"sort": "title", "limit": 2},
        )
        assert sorted_title.status_code == 200
        assert sorted_title.headers["X-Total-Count"] == "3"
        assert [d["title"] for d in sorted_title.json()] == [
            "Alpha Billing FAQ",
            "Beta 100% Uptime Runbook",
        ]

        summary = client.get("/api/v1/knowledge/summary")
        assert summary.status_code == 200
        body = summary.json()
        assert body["documents"] == {
            "total": 3,
            "queued": 0,
            "processing": 0,
            "completed": 2,
            "failed": 1,
        }
        assert body["chunks"] == {
            "total": 2,
            "knowledge_document": 2,
            "ticket_resolution": 0,
            "incident": 0,
        }
        assert body["llm_configured"] is True
        assert "sk-never-return-this" not in summary.text
        assert body["embedding_dim"] == 384
    finally:
        get_settings.cache_clear()


def test_semantic_search_and_sync_sources(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, session_factory, _users = env

    with session_factory() as db:
        db.add(
            Ticket(
                subject="Duplicate Invoice",
                description="Charged twice.",
                resolution="Issued refund via Stripe dashboard.",
                status="resolved",
            )
        )
        db.add(
            Incident(
                title="API Latency Spike",
                description="Mitigated by scaling read replicas.",
                status="resolved",
            )
        )
        db.commit()

    with patch(
        "app.services.rag.knowledge_ingestion.get_embedding_model",
        return_value=_DeterministicEncoder(),
    ):
        sync_t = client.post("/api/v1/knowledge/sync/ticket_resolution")
        sync_i = client.post("/api/v1/knowledge/sync/incident")
        sync_dup = client.post("/api/v1/knowledge/sync/ticket_resolution")

    assert sync_t.status_code == 200
    assert sync_t.json()["chunks_inserted"] == 1
    assert sync_i.status_code == 200
    assert sync_i.json()["chunks_inserted"] == 1
    assert sync_dup.status_code == 200
    assert sync_dup.json()["chunks_inserted"] == 0
    assert sync_dup.json()["chunks_skipped_duplicate"] == 1

    mocked_hit = RetrievedKnowledgeChunk(
        id=1,
        content="Issued refund via Stripe dashboard.",
        source_type="ticket_resolution",
        source_id=1,
        chunk_index=0,
        similarity_score=0.89,
        metadata={"status": "resolved"},
    )
    with patch(
        "app.services.rag.vector_retriever.similarity_search",
        return_value=[mocked_hit],
    ):
        found = client.post(
            "/api/v1/knowledge/search",
            json={"query": "refund duplicate charge", "top_k": 5},
        )
    assert found.status_code == 200
    assert found.json()["result_count"] == 1
    assert found.json()["results"][0]["source_type"] == "ticket_resolution"
    assert found.json()["results"][0]["similarity_score"] == 0.89

    with patch(
        "app.services.rag.vector_retriever.similarity_search",
        return_value=[],
    ):
        empty = client.post(
            "/api/v1/knowledge/search",
            json={"query": "unrelated query"},
        )
    assert empty.status_code == 200
    assert empty.json()["result_count"] == 0
    assert empty.json()["results"] == []


def test_knowledge_base_rbac(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, _sf, users = env
    app = client.app

    # Customer forbidden from every endpoint
    app.dependency_overrides[get_current_active_user] = lambda: users["customer"]
    assert client.get("/api/v1/knowledge/summary").status_code == 403
    assert client.get("/api/v1/knowledge/documents").status_code == 403
    assert client.get("/api/v1/knowledge/documents/1").status_code == 403
    assert (
        client.post("/api/v1/knowledge/documents", json=_sample_upload_payload()).status_code
        == 403
    )
    assert client.post("/api/v1/knowledge/documents/1/ingest").status_code == 403
    assert client.delete("/api/v1/knowledge/documents/1").status_code == 403
    assert (
        client.post("/api/v1/knowledge/search", json={"query": "hello"}).status_code
        == 403
    )
    assert client.post("/api/v1/knowledge/sync/incident").status_code == 403

    # Agent can read & search, cannot upload / retry / delete / sync
    app.dependency_overrides[get_current_active_user] = lambda: users["agent"]
    assert client.get("/api/v1/knowledge/summary").status_code == 200
    assert client.get("/api/v1/knowledge/documents").status_code == 200
    assert (
        client.post("/api/v1/knowledge/documents", json=_sample_upload_payload()).status_code
        == 403
    )
    assert client.post("/api/v1/knowledge/documents/1/ingest").status_code == 403
    assert client.delete("/api/v1/knowledge/documents/1").status_code == 403
    assert client.post("/api/v1/knowledge/sync/ticket_resolution").status_code == 403

    # Unauthenticated receives 401
    app.dependency_overrides.pop(get_current_active_user, None)
    assert client.get("/api/v1/knowledge/summary").status_code == 401
