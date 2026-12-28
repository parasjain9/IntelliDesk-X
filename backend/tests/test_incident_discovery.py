from collections.abc import Generator
from datetime import datetime, timedelta, timezone
import sys
import types
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.main import create_app
from app.models.incident import Incident
from app.models.ticket import Ticket
from app.models.user import User
from app.services.auth_service import hash_password
from app.services.ml.incident_discovery import (
    DEFAULT_EMBEDDING_MODEL,
    IncidentDiscoveryService,
    reset_incident_discovery_service,
)

TEST_JWT_SECRET = "test-only-discovery-secret-key-32bytes"


def _install_fake_encoder(
    monkeypatch: pytest.MonkeyPatch,
    mapping: dict[str, list[float]],
    *,
    load_error: Exception | None = None,
) -> MagicMock:
    """Install a deterministic mocked SentenceTransformer module."""
    fake_module = types.ModuleType("sentence_transformers")

    class _FakeEncoder:
        def encode(self, texts: list[str], **_kwargs) -> np.ndarray:
            vectors = []
            for text in texts:
                matched = None
                for key, vec in mapping.items():
                    if key in text:
                        matched = vec
                        break
                if matched is None:
                    raise AssertionError(f"No mock vector configured for: {text}")
                vectors.append(matched)
            arr = np.asarray(vectors, dtype=np.float32)
            norms = np.linalg.norm(arr, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            return arr / norms

    if load_error is not None:
        loader = MagicMock(side_effect=load_error)
    else:
        loader = MagicMock(return_value=_FakeEncoder())

    fake_module.SentenceTransformer = loader  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", fake_module)
    return loader


@pytest.fixture
def env(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    get_settings.cache_clear()
    reset_incident_discovery_service()

    engine = create_db_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)

    def _override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db

    with TestClient(test_app) as client:
        yield client, session_factory

    test_app.dependency_overrides.clear()
    reset_incident_discovery_service()
    engine.dispose()
    get_settings.cache_clear()


def _seed_user(
    session_factory: sessionmaker[Session],
    *,
    email: str,
    role: str,
    password: str = "StrongPass123!",
) -> User:
    with session_factory() as db:
        user = User(
            full_name=f"{role.title()} User",
            email=email,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def _login_headers(
    client: TestClient,
    email: str,
    password: str = "StrongPass123!",
) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _seed_tickets(
    session_factory: sessionmaker[Session],
    specs: list[dict],
) -> list[int]:
    ids: list[int] = []
    with session_factory() as db:
        for spec in specs:
            ticket = Ticket(**spec)
            db.add(ticket)
            db.flush()
            ids.append(ticket.id)
        db.commit()
    return ids


def test_successful_clustering_noise_timestamps_and_duplicate_prevention(
    monkeypatch: pytest.MonkeyPatch,
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="admin@example.com", role="admin")
    admin_headers = _login_headers(client, "admin@example.com")

    base_time = datetime(2026, 12, 28, 9, 0, tzinfo=timezone.utc)

    # 3 similar checkout outage tickets -> cluster 0
    # 1 isolated HR ticket -> noise (-1)
    # 1 pre-existing ticket already assigned to an incident -> excluded
    with session_factory() as db:
        existing_incident = Incident(title="Existing Incident")
        db.add(existing_incident)
        db.flush()
        existing_incident_id = existing_incident.id
        db.commit()

    ticket_ids = _seed_tickets(
        session_factory,
        [
            {
                "subject": "Checkout 504 timeout",
                "description": "Checkout API fails with 504.",
                "resolution": "Original resolution kept 1",
                "created_at": base_time,
            },
            {
                "subject": "Checkout 504 timeout",
                "description": "Payments fail during checkout.",
                "resolution": "Original resolution kept 2",
                "created_at": base_time + timedelta(minutes=10),
            },
            {
                "subject": "Checkout service down",
                "description": "Unable to complete checkout.",
                "created_at": base_time + timedelta(minutes=25),
            },
            {
                "subject": "Vacation balance inquiry",
                "description": "How many PTO days remain?",
                "created_at": base_time + timedelta(minutes=30),
            },
            {
                "subject": "Checkout 504 already linked",
                "description": "Already linked to an incident.",
                "incident_id": existing_incident_id,
                "created_at": base_time + timedelta(minutes=40),
            },
        ],
    )
    cluster_expected = set(ticket_ids[:3])
    noise_ticket_id = ticket_ids[3]
    already_linked_id = ticket_ids[4]

    loader = _install_fake_encoder(
        monkeypatch,
        {
            "Checkout 504 timeout": [1.0, 0.0, 0.0],
            "Checkout service down": [0.99, 0.05, 0.0],
            "Vacation balance inquiry": [0.0, 1.0, 0.0],
            "already linked": [1.0, 0.0, 0.0],
        },
    )

    response = client.post(
        "/api/v1/incidents/discover",
        json={"eps": 0.25, "min_samples": 3, "min_cluster_size": 3},
        headers=admin_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["tickets_processed"] == 4  # excludes pre-linked ticket
    assert body["clusters_discovered"] == 1
    assert body["incidents_created"] == 1
    assert body["noise_ticket_count"] == 1
    assert body["eps"] == 0.25
    assert body["min_samples"] == 3
    assert body["min_cluster_size"] == 3
    assert body["model_name"] == DEFAULT_EMBEDDING_MODEL
    assert loader.call_count == 1

    assert len(body["incidents"]) == 1
    discovered = body["incidents"][0]
    assert discovered["ticket_count"] == 3
    assert set(discovered["ticket_ids"]) == cluster_expected
    assert "Checkout 504 timeout" in discovered["title"]

    # Verify DB state: timestamps, original description/resolution preserved.
    with session_factory() as db:
        inc = db.get(Incident, discovered["incident_id"])
        assert inc is not None
        assert inc.cluster_label == discovered["cluster_label"]
        assert inc.first_seen_at.replace(tzinfo=None) == base_time.replace(tzinfo=None)
        assert inc.last_seen_at.replace(tzinfo=None) == (
            base_time + timedelta(minutes=25)
        ).replace(tzinfo=None)

        noise_ticket = db.get(Ticket, noise_ticket_id)
        assert noise_ticket is not None
        assert noise_ticket.incident_id is None

        already_linked = db.get(Ticket, already_linked_id)
        assert already_linked is not None
        assert already_linked.incident_id == existing_incident_id

        t1 = db.get(Ticket, ticket_ids[0])
        assert t1 is not None
        assert t1.description == "Checkout API fails with 504."
        assert t1.resolution == "Original resolution kept 1"

    # Second run must NOT create duplicate incidents.
    second_run = client.post(
        "/api/v1/incidents/discover",
        json={"eps": 0.25, "min_samples": 3, "min_cluster_size": 3},
        headers=admin_headers,
    )
    assert second_run.status_code == 200
    second_body = second_run.json()
    assert second_body["tickets_processed"] == 1  # only noise ticket remains
    assert second_body["clusters_discovered"] == 0
    assert second_body["incidents_created"] == 0
    assert second_body["noise_ticket_count"] == 1
    assert second_body["incidents"] == []
    # Model was not even reloaded or called again when < min_samples tickets remain.
    assert loader.call_count == 1


def test_minimum_cluster_size_prevents_small_incident_creation(
    monkeypatch: pytest.MonkeyPatch,
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_tickets(
        session_factory,
        [
            {"subject": "Small cluster A", "description": "Same issue"},
            {"subject": "Small cluster B", "description": "Same issue"},
            {"subject": "Small cluster C", "description": "Same issue"},
        ],
    )
    _install_fake_encoder(monkeypatch, {"Small cluster": [1.0, 0.0, 0.0]})

    service = IncidentDiscoveryService()
    with session_factory() as db:
        result = service.discover_incidents(
            db,
            eps=0.25,
            min_samples=2,
            min_cluster_size=4,
        )

    assert result.tickets_processed == 3
    assert result.clusters_discovered == 1
    assert result.incidents_created == 0
    assert result.noise_ticket_count == 3
    assert result.incidents == []

    with session_factory() as db:
        assert db.scalars(select(Incident)).all() == []
        assert all(t.incident_id is None for t in db.scalars(select(Ticket)).all())


def test_empty_ticket_dataset_does_not_load_model(
    monkeypatch: pytest.MonkeyPatch,
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    _, session_factory = env
    loader = _install_fake_encoder(monkeypatch, {})
    service = IncidentDiscoveryService()

    with session_factory() as db:
        result = service.discover_incidents(db)

    assert result.tickets_processed == 0
    assert result.clusters_discovered == 0
    assert result.incidents_created == 0
    assert result.noise_ticket_count == 0
    assert result.incidents == []
    assert loader.call_count == 0


def test_transaction_rollback_leaves_no_partial_incidents(
    monkeypatch: pytest.MonkeyPatch,
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    _, session_factory = env
    _seed_tickets(
        session_factory,
        [
            {"subject": "Outage A", "description": "Service down"},
            {"subject": "Outage B", "description": "Service down"},
            {"subject": "Outage C", "description": "Service down"},
        ],
    )
    _install_fake_encoder(monkeypatch, {"Outage": [1.0, 0.0, 0.0]})
    service = IncidentDiscoveryService()

    with session_factory() as db:
        with patch.object(
            db,
            "commit",
            side_effect=OperationalError("COMMIT", {}, Exception("simulated_db_crash")),
        ):
            with pytest.raises(OperationalError):
                service.discover_incidents(
                    db,
                    eps=0.25,
                    min_samples=3,
                    min_cluster_size=3,
                )

    with session_factory() as db:
        assert db.scalars(select(Incident)).all() == []
        assert all(t.incident_id is None for t in db.scalars(select(Ticket)).all())


def test_authorization_requires_admin(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="customer@example.com", role="customer")
    _seed_user(session_factory, email="agent@example.com", role="agent")
    _seed_user(session_factory, email="admin@example.com", role="admin")

    assert client.post("/api/v1/incidents/discover").status_code == 401
    assert (
        client.post(
            "/api/v1/incidents/discover",
            headers=_login_headers(client, "customer@example.com"),
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/incidents/discover",
            headers=_login_headers(client, "agent@example.com"),
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/incidents/discover",
            headers=_login_headers(client, "admin@example.com"),
        ).status_code
        == 200
    )


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"eps": 0.0},
        {"eps": -0.1},
        {"eps": 2.5},
        {"min_samples": 1},
        {"min_cluster_size": 1},
    ],
)
def test_invalid_discovery_parameters_rejected(
    env: tuple[TestClient, sessionmaker[Session]],
    invalid_payload: dict,
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="admin@example.com", role="admin")
    headers = _login_headers(client, "admin@example.com")

    response = client.post(
        "/api/v1/incidents/discover",
        json=invalid_payload,
        headers=headers,
    )
    assert response.status_code == 422


def test_model_load_failure_returns_503_without_leaking(
    monkeypatch: pytest.MonkeyPatch,
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env
    _seed_user(session_factory, email="admin@example.com", role="admin")
    headers = _login_headers(client, "admin@example.com")
    _seed_tickets(
        session_factory,
        [{"subject": f"Issue {i}", "description": "Details"} for i in range(5)],
    )
    _install_fake_encoder(
        monkeypatch,
        {},
        load_error=RuntimeError("secret_model_download_error"),
    )

    reset_incident_discovery_service()
    response = client.post(
        "/api/v1/incidents/discover",
        headers=headers,
    )
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Incident discovery embedding model could not be loaded."
    )
    assert "secret_model_download_error" not in response.text


def test_discover_endpoint_present_in_openapi_and_docs(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = env
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/incidents/discover" in paths
    assert "post" in paths["/api/v1/incidents/discover"]
    # Existing routes remain intact.
    assert "/api/v1/incidents" in paths
    assert "/api/v1/tickets" in paths
    assert "/api/v1/predictions/queue" in paths
    assert "/api/v1/predictions/sentiment" in paths
    assert "/api/v1/predictions/priority" in paths
    assert "/api/v1/predictions/similar-tickets" in paths
