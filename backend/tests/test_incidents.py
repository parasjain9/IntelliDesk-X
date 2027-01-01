from collections.abc import Generator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import app.models  # noqa: F401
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
            email="admin-incidents-test@example.com",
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


def _create_incident(
    client: TestClient,
    *,
    title: str = "EU Checkout Latency Spike",
    description: str | None = "Elevated p95 latency in EU region.",
    status: str = "open",
    severity: str | None = "high",
    cluster_label: int | None = 1,
) -> dict:
    payload: dict[str, object] = {
        "title": title,
        "status": status,
    }
    if description is not None:
        payload["description"] = description
    if severity is not None:
        payload["severity"] = severity
    if cluster_label is not None:
        payload["cluster_label"] = cluster_label

    response = client.post("/api/v1/incidents", json=payload)
    assert response.status_code == 201
    return response.json()


def _create_ticket(
    client: TestClient,
    *,
    subject: str = "Checkout timeout",
    description: str = "Requests fail with HTTP 504.",
) -> dict:
    response = client.post(
        "/api/v1/tickets",
        json={"subject": subject, "description": description},
    )
    assert response.status_code == 201
    return response.json()


def test_create_incident_success(client: TestClient) -> None:
    response = client.post(
        "/api/v1/incidents",
        json={
            "title": "  Auth Service Degradation  ",
            "description": "  Increased 500 errors on token refresh.  ",
            "severity": "critical",
            "cluster_label": 4,
            "first_seen_at": "2026-12-28T09:00:00Z",
            "last_seen_at": "2026-12-28T10:00:00Z",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert isinstance(data["id"], int)
    assert data["title"] == "Auth Service Degradation"
    assert data["description"] == "Increased 500 errors on token refresh."
    assert data["status"] == "open"
    assert data["severity"] == "critical"
    assert data["cluster_label"] == 4
    assert data["first_seen_at"] is not None
    assert data["last_seen_at"] is not None
    assert data["created_at"] is not None
    assert data["updated_at"] is not None


def test_get_incident_detail_includes_tickets(client: TestClient) -> None:
    incident = _create_incident(client)
    ticket = _create_ticket(client, subject="504 on checkout")

    assoc = client.post(f"/api/v1/incidents/{incident['id']}/tickets/{ticket['id']}")
    assert assoc.status_code == 200

    detail = client.get(f"/api/v1/incidents/{incident['id']}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["id"] == incident["id"]
    assert len(body["tickets"]) == 1
    assert body["tickets"][0]["id"] == ticket["id"]
    assert body["tickets"][0]["incident_id"] == incident["id"]


def test_missing_incident_returns_404(client: TestClient) -> None:
    ticket = _create_ticket(client)

    assert client.get("/api/v1/incidents/999999").status_code == 404
    assert (
        client.patch("/api/v1/incidents/999999", json={"status": "closed"}).status_code
        == 404
    )
    assert client.delete("/api/v1/incidents/999999").status_code == 404
    assert client.get("/api/v1/incidents/999999/tickets").status_code == 404
    assert (
        client.post(f"/api/v1/incidents/999999/tickets/{ticket['id']}").status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/incidents/999999/tickets/{ticket['id']}").status_code
        == 404
    )


def test_list_incidents_and_pagination(client: TestClient) -> None:
    for idx in range(5):
        _create_incident(client, title=f"Incident {idx}")

    page_one = client.get("/api/v1/incidents", params={"skip": 0, "limit": 2})
    page_two = client.get("/api/v1/incidents", params={"skip": 2, "limit": 2})
    page_three = client.get("/api/v1/incidents", params={"skip": 4, "limit": 2})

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


def test_filter_incidents_by_status_and_severity(client: TestClient) -> None:
    _create_incident(client, title="Open low", status="open", severity="low")
    _create_incident(
        client,
        title="Investigating high",
        status="investigating",
        severity="high",
    )
    _create_incident(
        client,
        title="Resolved high",
        status="resolved",
        severity="high",
    )

    by_status = client.get("/api/v1/incidents", params={"status": "investigating"})
    assert by_status.status_code == 200
    assert [item["title"] for item in by_status.json()] == ["Investigating high"]

    by_severity = client.get("/api/v1/incidents", params={"severity": "high"})
    assert by_severity.status_code == 200
    assert {item["title"] for item in by_severity.json()} == {
        "Investigating high",
        "Resolved high",
    }

    by_both = client.get(
        "/api/v1/incidents",
        params={"status": "resolved", "severity": "high"},
    )
    assert by_both.status_code == 200
    assert [item["title"] for item in by_both.json()] == ["Resolved high"]


def test_update_incident_success(client: TestClient) -> None:
    created = _create_incident(client, status="open", severity="medium")
    response = client.patch(
        f"/api/v1/incidents/{created['id']}",
        json={
            "status": "investigating",
            "severity": "critical",
            "description": "Root cause isolated to database failover.",
        },
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == created["id"]
    assert updated["title"] == created["title"]
    assert updated["status"] == "investigating"
    assert updated["severity"] == "critical"
    assert updated["description"] == "Root cause isolated to database failover."


def test_associate_list_and_prevent_duplicate_ticket(client: TestClient) -> None:
    incident_a = _create_incident(client, title="Incident A")
    incident_b = _create_incident(client, title="Incident B")
    ticket = _create_ticket(client, subject="Affected user ticket")

    # Missing ticket returns 404.
    assert (
        client.post(f"/api/v1/incidents/{incident_a['id']}/tickets/999999").status_code
        == 404
    )

    # First association succeeds.
    first_assoc = client.post(
        f"/api/v1/incidents/{incident_a['id']}/tickets/{ticket['id']}"
    )
    assert first_assoc.status_code == 200
    assert first_assoc.json()["incident_id"] == incident_a["id"]

    # Duplicate association to the same incident returns 409 Conflict.
    dup_assoc = client.post(
        f"/api/v1/incidents/{incident_a['id']}/tickets/{ticket['id']}"
    )
    assert dup_assoc.status_code == 409

    # Associating the same ticket with a different incident returns 409 Conflict.
    cross_assoc = client.post(
        f"/api/v1/incidents/{incident_b['id']}/tickets/{ticket['id']}"
    )
    assert cross_assoc.status_code == 409

    # Listing incident tickets returns the associated ticket.
    tickets_res = client.get(f"/api/v1/incidents/{incident_a['id']}/tickets")
    assert tickets_res.status_code == 200
    assert [item["id"] for item in tickets_res.json()] == [ticket["id"]]


def test_remove_ticket_from_incident(client: TestClient) -> None:
    incident = _create_incident(client)
    ticket = _create_ticket(client)

    assert (
        client.post(
            f"/api/v1/incidents/{incident['id']}/tickets/{ticket['id']}"
        ).status_code
        == 200
    )

    removed = client.delete(
        f"/api/v1/incidents/{incident['id']}/tickets/{ticket['id']}"
    )
    assert removed.status_code == 204
    assert removed.content == b""

    # Ticket still exists with incident_id set to None.
    ticket_after = client.get(f"/api/v1/tickets/{ticket['id']}")
    assert ticket_after.status_code == 200
    assert ticket_after.json()["incident_id"] is None

    # Removing an unassociated ticket returns 404.
    assert (
        client.delete(
            f"/api/v1/incidents/{incident['id']}/tickets/{ticket['id']}"
        ).status_code
        == 404
    )


def test_delete_incident_preserves_associated_tickets(client: TestClient) -> None:
    incident = _create_incident(client, title="Temporary incident")
    ticket_one = _create_ticket(client, subject="Ticket 1")
    ticket_two = _create_ticket(client, subject="Ticket 2")

    assert (
        client.post(
            f"/api/v1/incidents/{incident['id']}/tickets/{ticket_one['id']}"
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/incidents/{incident['id']}/tickets/{ticket_two['id']}"
        ).status_code
        == 200
    )

    delete_res = client.delete(f"/api/v1/incidents/{incident['id']}")
    assert delete_res.status_code == 204
    assert client.get(f"/api/v1/incidents/{incident['id']}").status_code == 404

    for ticket in (ticket_one, ticket_two):
        check = client.get(f"/api/v1/tickets/{ticket['id']}")
        assert check.status_code == 200
        assert check.json()["incident_id"] is None


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"title": ""},
        {"title": "   "},
        {"status": "pending"},
        {"severity": "urgent"},
        {
            "title": "Bad time range",
            "first_seen_at": "2026-12-28T12:00:00Z",
            "last_seen_at": "2026-12-28T11:00:00Z",
        },
    ],
)
def test_create_incident_validation_errors(
    client: TestClient,
    invalid_payload: dict,
) -> None:
    response = client.post("/api/v1/incidents", json=invalid_payload)
    assert response.status_code == 422


def test_update_incident_validation_errors(client: TestClient) -> None:
    created = _create_incident(client)

    assert (
        client.patch(
            f"/api/v1/incidents/{created['id']}", json={"title": "   "}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/incidents/{created['id']}", json={"status": None}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/incidents/{created['id']}", json={"severity": "blocker"}
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/incidents/{created['id']}",
            json={
                "first_seen_at": "2026-12-28T15:00:00Z",
                "last_seen_at": "2026-12-28T14:00:00Z",
            },
        ).status_code
        == 422
    )


def test_update_incident_rejects_last_seen_before_existing_first_seen(
    client: TestClient,
) -> None:
    created = client.post(
        "/api/v1/incidents",
        json={
            "title": "Timed incident",
            "first_seen_at": "2026-12-28T10:00:00Z",
            "last_seen_at": "2026-12-28T12:00:00Z",
        },
    ).json()

    response = client.patch(
        f"/api/v1/incidents/{created['id']}",
        json={"last_seen_at": "2026-12-28T09:00:00Z"},
    )
    assert response.status_code == 422


def test_database_errors_do_not_leak_internal_details(client: TestClient) -> None:
    secret_error = OperationalError(
        "SELECT * FROM secret_table",
        {},
        Exception("secret_db_password"),
    )
    with patch(
        "app.services.incident_service.get_incidents",
        side_effect=secret_error,
    ):
        response = client.get("/api/v1/incidents")

    assert response.status_code == 500
    body = response.json()
    assert body["detail"] == "A database error occurred while processing the request."
    assert "secret_db_password" not in str(body)
    assert "secret_table" not in str(body)


def test_incident_routes_present_in_openapi_and_docs(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200

    paths = client.get("/openapi.json").json()["paths"]
    assert "post" in paths["/api/v1/incidents"]
    assert "get" in paths["/api/v1/incidents"]
    assert "get" in paths["/api/v1/incidents/{incident_id}"]
    assert "patch" in paths["/api/v1/incidents/{incident_id}"]
    assert "delete" in paths["/api/v1/incidents/{incident_id}"]
    assert "get" in paths["/api/v1/incidents/{incident_id}/tickets"]
    assert "post" in paths["/api/v1/incidents/{incident_id}/tickets/{ticket_id}"]
    assert "delete" in paths["/api/v1/incidents/{incident_id}/tickets/{ticket_id}"]
    assert "/api/v1/incidents/summary" in paths
    assert "get" in paths["/api/v1/incidents/summary"]


def test_list_incidents_search_and_total_count(client: TestClient) -> None:
    _create_incident(
        client,
        title="EU Checkout Latency Spike",
        description="Elevated p95 latency on payment gateway.",
        status="open",
        severity="high",
    )
    _create_incident(
        client,
        title="SSO SAML Outage",
        description="Callback gateway returned 502 errors.",
        status="investigating",
        severity="critical",
    )
    _create_incident(
        client,
        title="99% Disk Alert on Worker_01",
        description="Temp logs filled partition.",
        status="resolved",
        severity="low",
    )

    by_title = client.get("/api/v1/incidents", params={"q": "checkout"})
    assert by_title.status_code == 200
    assert by_title.headers["X-Total-Count"] == "1"
    assert [item["title"] for item in by_title.json()] == ["EU Checkout Latency Spike"]

    by_both = client.get("/api/v1/incidents", params={"q": "GATEWAY"})
    assert by_both.status_code == 200
    assert by_both.headers["X-Total-Count"] == "2"
    assert {item["title"] for item in by_both.json()} == {
        "EU Checkout Latency Spike",
        "SSO SAML Outage",
    }

    by_combined = client.get(
        "/api/v1/incidents",
        params={"q": "gateway", "status": "investigating"},
    )
    assert by_combined.status_code == 200
    assert by_combined.headers["X-Total-Count"] == "1"
    assert [item["title"] for item in by_combined.json()] == ["SSO SAML Outage"]

    # LIKE wildcards are matched literally
    pct = client.get("/api/v1/incidents", params={"q": "99%"})
    assert pct.status_code == 200
    assert pct.headers["X-Total-Count"] == "1"
    assert [item["title"] for item in pct.json()] == ["99% Disk Alert on Worker_01"]

    underscore = client.get("/api/v1/incidents", params={"q": "worker_01"})
    assert underscore.status_code == 200
    assert underscore.headers["X-Total-Count"] == "1"
    assert [item["title"] for item in underscore.json()] == [
        "99% Disk Alert on Worker_01"
    ]

    # Blank search returns total count accurately across pagination
    blank = client.get("/api/v1/incidents", params={"q": "   ", "limit": 1})
    assert blank.status_code == 200
    assert blank.headers["X-Total-Count"] == "3"
    assert len(blank.json()) == 1


def test_incident_summary_counts_and_severity_breakdown(client: TestClient) -> None:
    empty = client.get("/api/v1/incidents/summary")
    assert empty.status_code == 200
    assert empty.json() == {
        "total": 0,
        "open": 0,
        "investigating": 0,
        "resolved": 0,
        "closed": 0,
        "by_severity": {
            "low": 0,
            "medium": 0,
            "high": 0,
            "critical": 0,
            "unset": 0,
        },
    }

    _create_incident(client, title="Inc 1", status="open", severity="critical")
    _create_incident(client, title="Inc 2", status="open", severity="high")
    _create_incident(client, title="Inc 3", status="investigating", severity="high")
    _create_incident(client, title="Inc 4", status="resolved", severity="medium")
    _create_incident(client, title="Inc 5", status="closed", severity=None)

    summary = client.get("/api/v1/incidents/summary")
    assert summary.status_code == 200
    assert summary.json() == {
        "total": 5,
        "open": 2,
        "investigating": 1,
        "resolved": 1,
        "closed": 1,
        "by_severity": {
            "low": 0,
            "medium": 1,
            "high": 2,
            "critical": 1,
            "unset": 1,
        },
    }


def test_incident_summary_and_search_rbac() -> None:
    engine = create_db_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    session_factory = create_session_factory(engine)

    with session_factory() as seed_session:
        customer = User(
            full_name="Customer User",
            email="cust-inc@example.com",
            role="customer",
            is_active=True,
        )
        agent = User(
            full_name="Agent User",
            email="agent-inc@example.com",
            role="agent",
            is_active=True,
        )
        seed_session.add_all([customer, agent])
        seed_session.commit()
        seed_session.refresh(customer)
        seed_session.refresh(agent)

    def _override_get_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = create_app()
    test_app.dependency_overrides[get_db] = _override_get_db

    with TestClient(test_app) as test_client:
        test_app.dependency_overrides[get_current_active_user] = lambda: customer
        assert test_client.get("/api/v1/incidents/summary").status_code == 403
        assert test_client.get("/api/v1/incidents", params={"q": "x"}).status_code == 403

        test_app.dependency_overrides[get_current_active_user] = lambda: agent
        assert test_client.get("/api/v1/incidents/summary").status_code == 200
        assert test_client.get("/api/v1/incidents", params={"q": "x"}).status_code == 200
        assert (
            test_client.post("/api/v1/incidents", json={"title": "Denied"}).status_code
            == 403
        )

    test_app.dependency_overrides.clear()
    engine.dispose()
