from collections.abc import Generator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import get_settings
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.core.rate_limit import reset_rate_limiters
from app.main import create_app
from app.models.user import User
from app.services.auth_service import verify_password
from scripts.provision_staff_user import ProvisioningError, provision_staff_user

TEST_JWT_SECRET = "test-only-secret-key-not-for-production-32b"


@pytest.fixture
def env(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("EMAIL_VERIFICATION_ENABLED", "false")
    get_settings.cache_clear()
    reset_rate_limiters()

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

    try:
        with TestClient(test_app) as client:
            yield client, session_factory
    finally:
        test_app.dependency_overrides.clear()
        engine.dispose()
        reset_rate_limiters()
        get_settings.cache_clear()


def _login_headers(client: TestClient, email: str, password: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_staff_provisioning_creates_promotes_and_validates(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    _, session_factory = env

    with session_factory() as db:
        # Invalid inputs fail clearly.
        with pytest.raises(ProvisioningError):
            provision_staff_user(
                db,
                email="not-an-email",
                full_name="Bad Email",
                password="StrongPassword123!",
                role="agent",
            )
        with pytest.raises(ProvisioningError):
            provision_staff_user(
                db,
                email="badrole@example.com",
                full_name="Bad Role",
                password="StrongPassword123!",
                role="customer",
            )
        with pytest.raises(ProvisioningError):
            provision_staff_user(
                db,
                email="weak@example.com",
                full_name="Weak Pw",
                password="short",
                role="agent",
            )

        # Create verified active support agent with Argon2 hash.
        agent, action = provision_staff_user(
            db,
            email="  AGENT@Example.com  ",
            full_name="Support Agent",
            password="StrongAgentPassword123!",
            role="agent",
        )
        assert action == "created"
        assert agent.email == "agent@example.com"
        assert agent.role == "agent"
        assert agent.is_active is True
        assert agent.is_email_verified is True
        assert agent.password_hash is not None
        assert agent.password_hash.startswith("$argon2")
        assert verify_password("StrongAgentPassword123!", agent.password_hash)

        # Refuse accidental overwrite without explicit flag.
        with pytest.raises(ProvisioningError):
            provision_staff_user(
                db,
                email="agent@example.com",
                full_name="Support Agent",
                password="DifferentPassword123!",
                role="admin",
            )

        # Explicit promotion changes role and increments token_version without altering password.
        old_hash = agent.password_hash
        promoted, promote_action = provision_staff_user(
            db,
            email="agent@example.com",
            role="admin",
            promote_existing=True,
        )
        assert promote_action == "promoted"
        assert promoted.role == "admin"
        assert promoted.token_version == 1
        assert promoted.password_hash == old_hash

        # Re-running with same role is an idempotent no-op.
        same, noop_action = provision_staff_user(
            db,
            email="agent@example.com",
            role="admin",
            promote_existing=True,
        )
        assert noop_action == "unchanged"
        assert same.token_version == 1


def test_end_to_end_customer_and_support_agent_workflow(
    env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = env

    # Provision two separate support agents via backend script (never public registration).
    with session_factory() as db:
        provision_staff_user(
            db,
            email="agent1@example.com",
            full_name="Jordan Agent",
            password="AgentOnePassword123!",
            role="agent",
        )
        provision_staff_user(
            db,
            email="agent2@example.com",
            full_name="Taylor Agent",
            password="AgentTwoPassword123!",
            role="agent",
        )

    # 1. Customer registers via public endpoint (role cannot be escalated).
    reg_a = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Alice Customer",
            "email": "alice@example.com",
            "password": "AlicePassword123!",
            "role": "admin",  # Must be ignored/rejected by public registration schema.
        },
    )
    assert reg_a.status_code in (201, 422)
    if reg_a.status_code == 422:
        reg_a = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "Alice Customer",
                "email": "alice@example.com",
                "password": "AlicePassword123!",
            },
        )
    assert reg_a.status_code == 201
    assert reg_a.json()["role"] == "customer"

    reg_b = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Bob Customer",
            "email": "bob@example.com",
            "password": "BobPassword123!",
        },
    )
    assert reg_b.status_code == 201

    alice_headers = _login_headers(client, "alice@example.com", "AlicePassword123!")
    bob_headers = _login_headers(client, "bob@example.com", "BobPassword123!")

    # Customer creates a real support ticket.
    create_res = client.post(
        "/api/v1/tickets",
        json={
            "subject": "Billing invoice missing PDF",
            "description": "Unable to download January invoice PDF from account portal.",
            "queue": "Billing and Payments",
            "priority": "high",
        },
        headers=alice_headers,
    )
    assert create_res.status_code == 201
    created = create_res.json()
    ticket_id = created["id"]
    assert created["status"] == "open"
    assert created["priority"] == "high"
    assert created["queue"] == "Billing and Payments"
    assert created["created_by_name"] == "Alice Customer"
    assert created["created_by_email"] == "alice@example.com"
    assert created["assigned_to_id"] is None

    # Customer cannot access staff-only endpoints or other customers' tickets.
    assert (
        client.get(f"/api/v1/tickets/{ticket_id}", headers=bob_headers).status_code
        == 403
    )
    assert (
        client.post(f"/api/v1/tickets/{ticket_id}/claim", headers=alice_headers).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_id}",
            json={"status": "resolved"},
            headers=alice_headers,
        ).status_code
        == 403
    )
    assert client.get("/api/v1/incidents", headers=alice_headers).status_code == 403
    assert (
        client.get("/api/v1/intelligence/overview", headers=alice_headers).status_code
        == 403
    )

    # 2. Support agent logs in separately and sees the incoming ticket.
    agent1_headers = _login_headers(
        client, "agent1@example.com", "AgentOnePassword123!"
    )
    agent2_headers = _login_headers(
        client, "agent2@example.com", "AgentTwoPassword123!"
    )
    agent_list = client.get("/api/v1/tickets", headers=agent1_headers)
    assert agent_list.status_code == 200
    assert any(t["id"] == ticket_id for t in agent_list.json())

    # Agent can access Incidents and AI Intelligence overview.
    assert client.get("/api/v1/incidents", headers=agent1_headers).status_code == 200
    assert (
        client.get("/api/v1/intelligence/overview", headers=agent1_headers).status_code
        == 200
    )

    # Agent 1 claims the unassigned ticket; Agent 2 cannot steal or edit it.
    claim_res = client.post(
        f"/api/v1/tickets/{ticket_id}/claim",
        headers=agent1_headers,
    )
    assert claim_res.status_code == 200
    assert claim_res.json()["assigned_to_name"] == "Jordan Agent"

    # Idempotent re-claim by same agent succeeds.
    assert (
        client.post(
            f"/api/v1/tickets/{ticket_id}/claim",
            headers=agent1_headers,
        ).status_code
        == 200
    )
    # Different agent receives 409 Conflict on claim and 403 Forbidden on update.
    assert (
        client.post(
            f"/api/v1/tickets/{ticket_id}/claim",
            headers=agent2_headers,
        ).status_code
        == 409
    )
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_id}",
            json={"status": "resolved"},
            headers=agent2_headers,
        ).status_code
        == 403
    )

    # 3. Agent 1 responds and updates status.
    update_res = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={
            "status": "resolved",
            "resolution": "Regenerated your January PDF invoice. Please refresh your portal.",
        },
        headers=agent1_headers,
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["status"] == "resolved"
    assert (
        updated["resolution"]
        == "Regenerated your January PDF invoice. Please refresh your portal."
    )

    # 4. Customer logs in again and sees the updated status and response.
    alice_fresh_headers = _login_headers(
        client, "alice@example.com", "AlicePassword123!"
    )
    alice_ticket = client.get(
        f"/api/v1/tickets/{ticket_id}",
        headers=alice_fresh_headers,
    )
    assert alice_ticket.status_code == 200
    body = alice_ticket.json()
    assert body["status"] == "resolved"
    assert (
        body["resolution"]
        == "Regenerated your January PDF invoice. Please refresh your portal."
    )
    assert body["assigned_to_name"] == "Jordan Agent"

    # Sensitive fields are never exposed.
    assert "password_hash" not in body
    assert "token_version" not in body

    with session_factory() as db:
        users = db.scalars(select(User)).all()
        assert len(users) == 4
