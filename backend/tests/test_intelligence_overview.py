from collections.abc import Generator
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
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
            full_name="Intel Admin",
            email="secret-admin@example.com",
            role="admin",
            is_active=True,
        )
        agent = User(
            full_name="Intel Agent",
            email="secret-agent@example.com",
            role="agent",
            is_active=True,
        )
        customer = User(
            full_name="Intel Customer",
            email="private-customer@example.com",
            role="customer",
            is_active=True,
        )
        seed.add_all([admin, agent, customer])
        seed.commit()
        for u in (admin, agent, customer):
            seed.refresh(u)

        now = datetime.now(timezone.utc)
        old = now - timedelta(days=15)

        inc = Incident(
            title="Discovered Outage",
            status="investigating",
            severity="high",
            cluster_label=0,
        )
        seed.add(inc)
        seed.flush()

        seed.add_all(
            [
                Ticket(
                    subject="VPN outage",
                    description="Cannot connect",
                    status="open",
                    priority="high",
                    queue="IT Support",
                    sentiment="negative",
                    language="en",
                    created_by_id=customer.id,
                    assigned_to_id=agent.id,
                    incident_id=inc.id,
                    created_at=now,
                ),
                Ticket(
                    subject="VPN outage",
                    description="Still down",
                    status="resolved",
                    priority="high",
                    queue="IT Support",
                    sentiment="negative",
                    language="en",
                    created_by_id=customer.id,
                    assigned_to_id=agent.id,
                    incident_id=None,
                    created_at=now,
                ),
                Ticket(
                    subject="Old billing query",
                    description="Invoice copy",
                    status="closed",
                    priority="low",
                    queue="Billing and Payments",
                    sentiment="neutral",
                    language="de",
                    created_by_id=customer.id,
                    assigned_to_id=None,
                    incident_id=None,
                    created_at=old,
                ),
            ]
        )

        seed.add(
            KnowledgeDocument(
                title="VPN FAQ",
                filename="vpn.md",
                content_type="text/markdown",
                content="Restart client",
                content_hash="a" * 64,
                file_size_bytes=14,
                status="completed",
                chunk_count=1,
            )
        )
        seed.add(
            KnowledgeChunk(
                content="Restart VPN client",
                embedding=[0.0] * EMBEDDING_DIMENSION,
                source_type="knowledge_document",
                source_id=1,
                chunk_index=0,
                chunk_metadata={},
            )
        )
        seed.commit()
        for u in (admin, agent, customer):
            seed.refresh(u)
            seed.expunge(u)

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


def test_overview_returns_real_insights_and_no_pii_or_secrets(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _sf, users = env
    monkeypatch.setenv("LLM_API_KEY", "sk-top-secret-key")
    monkeypatch.setenv("QUEUE_MODEL_PATH", "ml/artifacts/does_not_exist.joblib")
    get_settings.cache_clear()
    try:
        response = client.get("/api/v1/intelligence/overview")
    finally:
        get_settings.cache_clear()

    assert response.status_code == 200
    raw = response.text
    assert "sk-top-secret-key" not in raw
    assert "private-customer@example.com" not in raw
    assert "does_not_exist.joblib" not in raw

    body = response.json()
    assert body["retrieval_telemetry_available"] is False
    assert len(body["dataset_limitations"]) >= 1

    # Ticket aggregations
    tickets = body["tickets"]
    assert tickets["total"] == 3
    assert tickets["open"] == 1
    assert tickets["resolved"] == 1
    assert tickets["closed"] == 1
    assert tickets["recent_7d_count"] == 2
    assert tickets["unassigned_to_incident_count"] == 2
    assert tickets["resolution_rate_pct"] == 66.7

    # Incident aggregations
    assert body["incidents"]["total"] == 1
    assert body["incidents"]["discovered_cluster_count"] == 1

    # Knowledge counts
    assert body["knowledge"]["total_documents"] == 1
    assert body["knowledge"]["total_chunks"] == 1

    # Customer intelligence (anonymized IDs + repeated subjects + workload)
    ci = body["customer_intelligence"]
    assert ci["recurring_subjects"] == [{"subject": "VPN outage", "count": 2}]
    assert ci["top_customers"][0]["customer_id"] == users["customer"].id
    assert ci["top_customers"][0]["total_tickets"] == 3
    assert any(
        row["agent_id"] == users["agent"].id and row["assigned_tickets"] == 2
        for row in ci["agent_workload"]
    )

    # Model availability reflects missing queue artifact & configured LLM
    models = {m["key"]: m for m in body["models"]}
    assert models["queue_classifier"]["available"] is False
    assert models["queue_classifier"]["confidence_supported"] is False
    assert models["priority_predictor"]["confidence_supported"] is False
    assert models["sentiment_analyzer"]["confidence_supported"] is True
    assert models["rag_assistant"]["available"] is True


def test_overview_rbac(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, _sf, users = env
    app = client.app

    app.dependency_overrides[get_current_active_user] = lambda: users["customer"]
    assert client.get("/api/v1/intelligence/overview").status_code == 403

    app.dependency_overrides[get_current_active_user] = lambda: users["agent"]
    assert client.get("/api/v1/intelligence/overview").status_code == 200

    app.dependency_overrides.pop(get_current_active_user, None)
    assert client.get("/api/v1/intelligence/overview").status_code == 401
