from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session

import app.models  # noqa: F401  (ensure all models are registered on Base.metadata)
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.core.security import get_current_active_user
from app.main import create_app
from app.models.user import User


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide a TestClient backed by an isolated SQLite in-memory database."""
    engine = create_db_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)

    with session_factory() as seed_session:
        admin_user = User(
            full_name="Test Admin",
            email="admin-tickets-test@example.com",
            role="admin",
            is_active=True,
        )
        seed_session.add(admin_user)
        seed_session.commit()
        seed_session.refresh(admin_user)

    def _override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db
    test_app.dependency_overrides[get_current_active_user] = lambda: admin_user

    with TestClient(test_app) as test_client:
        yield test_client

    test_app.dependency_overrides.clear()
    engine.dispose()


def _create_sample_ticket(
    client: TestClient,
    *,
    subject: str = "Payment gateway timeout",
    description: str = "Checkout requests time out after 30 seconds.",
    status: str = "open",
    priority: str | None = "high",
    queue: str | None = "Billing and Payments",
    language: str | None = "en",
) -> dict:
    payload: dict[str, object] = {
        "subject": subject,
        "description": description,
        "status": status,
    }
    if priority is not None:
        payload["priority"] = priority
    if queue is not None:
        payload["queue"] = queue
    if language is not None:
        payload["language"] = language

    response = client.post("/api/v1/tickets", json=payload)
    assert response.status_code == 201
    return response.json()


def test_create_ticket_success(client: TestClient) -> None:
    response = client.post(
        "/api/v1/tickets",
        json={
            "subject": "  VPN connectivity issue  ",
            "description": "  Cannot connect to corporate VPN.  ",
            "priority": "urgent",
            "queue": "IT Support",
            "language": "en",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert isinstance(data["id"], int)
    assert data["subject"] == "VPN connectivity issue"
    assert data["description"] == "Cannot connect to corporate VPN."
    assert data["status"] == "open"
    assert data["priority"] == "urgent"
    assert data["queue"] == "IT Support"
    assert data["language"] == "en"
    assert "password_hash" not in data
    assert data["created_at"] is not None
    assert data["updated_at"] is not None


def test_get_existing_ticket(client: TestClient) -> None:
    created = _create_sample_ticket(client, subject="Export CSV broken")
    response = client.get(f"/api/v1/tickets/{created['id']}")
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert response.json()["subject"] == "Export CSV broken"


def test_get_missing_ticket_returns_404(client: TestClient) -> None:
    response = client.get("/api/v1/tickets/999999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_list_tickets(client: TestClient) -> None:
    _create_sample_ticket(client, subject="Ticket A")
    _create_sample_ticket(client, subject="Ticket B")

    response = client.get("/api/v1/tickets")
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 2
    assert {item["subject"] for item in items} == {"Ticket A", "Ticket B"}


def test_list_tickets_pagination(client: TestClient) -> None:
    for idx in range(5):
        _create_sample_ticket(client, subject=f"Ticket {idx}")

    page_one = client.get("/api/v1/tickets", params={"skip": 0, "limit": 2})
    page_two = client.get("/api/v1/tickets", params={"skip": 2, "limit": 2})
    page_three = client.get("/api/v1/tickets", params={"skip": 4, "limit": 2})

    assert page_one.status_code == 200
    assert page_two.status_code == 200
    assert page_three.status_code == 200

    ids_one = [item["id"] for item in page_one.json()]
    ids_two = [item["id"] for item in page_two.json()]
    ids_three = [item["id"] for item in page_three.json()]

    assert len(ids_one) == 2
    assert len(ids_two) == 2
    assert len(ids_three) == 1
    assert len(set(ids_one + ids_two + ids_three)) == 5


def test_filter_tickets_by_status(client: TestClient) -> None:
    _create_sample_ticket(client, subject="Open item", status="open")
    _create_sample_ticket(client, subject="Working item", status="in_progress")
    _create_sample_ticket(client, subject="Done item", status="resolved")

    response = client.get("/api/v1/tickets", params={"status": "in_progress"})
    assert response.status_code == 200
    items = response.json()
    assert len(items) == 1
    assert items[0]["subject"] == "Working item"
    assert items[0]["status"] == "in_progress"


def test_filter_tickets_by_priority_and_queue(client: TestClient) -> None:
    _create_sample_ticket(
        client,
        subject="Low billing",
        priority="low",
        queue="Billing and Payments",
    )
    _create_sample_ticket(
        client,
        subject="High billing",
        priority="high",
        queue="Billing and Payments",
    )
    _create_sample_ticket(
        client,
        subject="High tech",
        priority="high",
        queue="Technical Support",
    )

    by_priority = client.get("/api/v1/tickets", params={"priority": "low"})
    assert by_priority.status_code == 200
    assert [item["subject"] for item in by_priority.json()] == ["Low billing"]

    by_both = client.get(
        "/api/v1/tickets",
        params={"priority": "high", "queue": "Technical Support"},
    )
    assert by_both.status_code == 200
    assert [item["subject"] for item in by_both.json()] == ["High tech"]


def test_update_ticket_success(client: TestClient) -> None:
    created = _create_sample_ticket(
        client,
        subject="Dashboard slow",
        priority="medium",
        status="open",
    )

    response = client.patch(
        f"/api/v1/tickets/{created['id']}",
        json={
            "status": "resolved",
            "priority": "low",
            "resolution": "Cleared stale cache entries.",
        },
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == created["id"]
    assert updated["subject"] == "Dashboard slow"
    assert updated["status"] == "resolved"
    assert updated["priority"] == "low"
    assert updated["resolution"] == "Cleared stale cache entries."


def test_update_missing_ticket_returns_404(client: TestClient) -> None:
    response = client.patch("/api/v1/tickets/999999", json={"status": "closed"})
    assert response.status_code == 404


def test_delete_ticket_success_and_missing(client: TestClient) -> None:
    created = _create_sample_ticket(client, subject="Delete me")

    delete_response = client.delete(f"/api/v1/tickets/{created['id']}")
    assert delete_response.status_code == 204
    assert delete_response.content == b""

    get_after_delete = client.get(f"/api/v1/tickets/{created['id']}")
    assert get_after_delete.status_code == 404

    delete_missing = client.delete(f"/api/v1/tickets/{created['id']}")
    assert delete_missing.status_code == 404


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"subject": "", "description": "Valid description"},
        {"subject": "   ", "description": "Valid description"},
        {"subject": "Valid subject", "description": "   "},
        {"description": "Missing subject"},
        {"subject": "Valid subject", "description": "Valid", "status": "pending"},
        {"subject": "Valid subject", "description": "Valid", "priority": "critical"},
    ],
)
def test_create_ticket_validation_errors(
    client: TestClient,
    invalid_payload: dict,
) -> None:
    response = client.post("/api/v1/tickets", json=invalid_payload)
    assert response.status_code == 422


def test_update_ticket_rejects_invalid_values(client: TestClient) -> None:
    created = _create_sample_ticket(client)

    assert (
        client.patch(
            f"/api/v1/tickets/{created['id']}", json={"status": None}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/tickets/{created['id']}", json={"priority": "blocker"}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/tickets/{created['id']}", json={"subject": "   "}
        ).status_code
        == 422
    )


def test_list_tickets_rejects_invalid_pagination(client: TestClient) -> None:
    assert client.get("/api/v1/tickets", params={"skip": -1}).status_code == 422
    assert client.get("/api/v1/tickets", params={"limit": 0}).status_code == 422
    assert client.get("/api/v1/tickets", params={"limit": 101}).status_code == 422


def test_ticket_routes_present_in_openapi_and_docs(client: TestClient) -> None:
    docs_response = client.get("/docs")
    assert docs_response.status_code == 200

    openapi = client.get("/openapi.json").json()
    paths = openapi["paths"]

    assert "/api/v1/tickets" in paths
    assert "post" in paths["/api/v1/tickets"]
    assert "get" in paths["/api/v1/tickets"]

    assert "/api/v1/tickets/{ticket_id}" in paths
    assert "get" in paths["/api/v1/tickets/{ticket_id}"]
    assert "patch" in paths["/api/v1/tickets/{ticket_id}"]
    assert "delete" in paths["/api/v1/tickets/{ticket_id}"]
