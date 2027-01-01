from collections.abc import Generator
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.core.security import get_current_active_user
from app.main import create_app
from app.models.activity_log import ActivityLog
from app.models.notification import Notification
from app.models.ticket import Ticket
from app.models.user import User
from app.schemas.ticket import TicketCreate
from app.services import notification_service, ticket_service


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
            full_name="Notif Admin",
            email="n-admin@example.com",
            role="admin",
            is_active=True,
        )
        agent = User(
            full_name="Notif Agent",
            email="n-agent@example.com",
            role="agent",
            is_active=True,
        )
        customer_a = User(
            full_name="Customer A",
            email="n-cust-a@example.com",
            role="customer",
            is_active=True,
        )
        customer_b = User(
            full_name="Customer B",
            email="n-cust-b@example.com",
            role="customer",
            is_active=True,
        )
        seed.add_all([admin, agent, customer_a, customer_b])
        seed.commit()
        for u in (admin, agent, customer_a, customer_b):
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

    with TestClient(test_app) as client:
        yield client, session_factory, {
            "admin": admin,
            "agent": agent,
            "customer_a": customer_a,
            "customer_b": customer_b,
        }

    test_app.dependency_overrides.clear()
    engine.dispose()


def test_ticket_lifecycle_notifications_and_noop_skip(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, _sf, users = env
    app = client.app

    # Customer A creates a ticket -> admin notified (Customer A not self-notified)
    app.dependency_overrides[get_current_active_user] = lambda: users["customer_a"]
    created = client.post(
        "/api/v1/tickets",
        json={"subject": "Billing issue", "description": "Duplicate charge."},
    )
    assert created.status_code == 201
    ticket_id = created.json()["id"]

    # Admin sees 1 unread notification
    app.dependency_overrides[get_current_active_user] = lambda: users["admin"]
    assert client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 1
    admin_notifs = client.get("/api/v1/notifications").json()
    assert admin_notifs[0]["event_type"] == "ticket_created"
    assert "n-cust-a@example.com" not in str(admin_notifs)

    # Admin updates status & priority -> Customer A receives 2 notifications
    upd = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"status": "in_progress", "priority": "high"},
    )
    assert upd.status_code == 200

    # No-op update with identical values creates ZERO extra notifications
    noop = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        json={"status": "in_progress", "priority": "high"},
    )
    assert noop.status_code == 200

    app.dependency_overrides[get_current_active_user] = lambda: users["customer_a"]
    assert client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 2
    cust_notifs = client.get("/api/v1/notifications").json()
    assert {n["event_type"] for n in cust_notifs} == {
        "ticket_status_changed",
        "ticket_priority_changed",
    }

    # Customer B has zero notifications and cannot read Customer A's notification
    app.dependency_overrides[get_current_active_user] = lambda: users["customer_b"]
    assert client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 0
    assert client.get("/api/v1/notifications").json() == []
    cross_read = client.patch(f"/api/v1/notifications/{cust_notifs[0]['id']}/read")
    assert cross_read.status_code == 404

    # Customer A marks one read, then marks all read
    app.dependency_overrides[get_current_active_user] = lambda: users["customer_a"]
    mark_one = client.patch(f"/api/v1/notifications/{cust_notifs[0]['id']}/read")
    assert mark_one.status_code == 200
    assert mark_one.json()["is_read"] is True
    assert client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 1

    mark_all = client.post("/api/v1/notifications/read-all")
    assert mark_all.status_code == 200
    assert mark_all.json()["updated_count"] == 1
    assert client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 0


def test_incident_events_notify_staff_only_and_activity_scoping(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, _sf, users = env
    app = client.app

    # Customer A creates a ticket
    app.dependency_overrides[get_current_active_user] = lambda: users["customer_a"]
    ticket_id = client.post(
        "/api/v1/tickets",
        json={"subject": "API timeout", "description": "504 errors."},
    ).json()["id"]

    # Admin creates an incident, updates severity, links ticket
    app.dependency_overrides[get_current_active_user] = lambda: users["admin"]
    inc_id = client.post(
        "/api/v1/incidents",
        json={"title": "EU API Outage", "severity": "high"},
    ).json()["id"]
    client.patch(f"/api/v1/incidents/{inc_id}", json={"severity": "critical"})
    client.post(f"/api/v1/incidents/{inc_id}/tickets/{ticket_id}")

    # Agent receives incident notifications (not Customer A!)
    app.dependency_overrides[get_current_active_user] = lambda: users["agent"]
    agent_notifs = client.get("/api/v1/notifications", params={"category": "incident"})
    assert agent_notifs.status_code == 200
    assert {n["event_type"] for n in agent_notifs.json()} == {
        "incident_created",
        "incident_severity_changed",
    }

    # Customer A must NOT receive internal incident notifications or incident activity
    app.dependency_overrides[get_current_active_user] = lambda: users["customer_a"]
    assert client.get("/api/v1/notifications/unread-count").json()["unread_count"] == 0
    cust_activity = client.get("/api/v1/activity")
    assert cust_activity.status_code == 200
    assert all(a["entity_type"] == "ticket" for a in cust_activity.json())
    assert all(a["entity_id"] == ticket_id for a in cust_activity.json())

    # Admin sees full activity stream with X-Total-Count
    app.dependency_overrides[get_current_active_user] = lambda: users["admin"]
    admin_activity = client.get("/api/v1/activity")
    assert admin_activity.status_code == 200
    assert int(admin_activity.headers["X-Total-Count"]) >= 4
    assert "n-cust-a@example.com" not in admin_activity.text


def test_duplicate_dedup_key_does_not_fail_or_duplicate(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    _client, sf, users = env
    with sf() as db:
        notification_service._stage_notifications(
            db,
            [users["admin"].id, users["admin"].id],
            actor_id=users["customer_a"].id,
            category="system",
            event_type="system_notice",
            title="Test",
            message="Once",
            dedup_prefix="unique_test:1",
        )
        notification_service._stage_notifications(
            db,
            [users["admin"].id],
            actor_id=users["customer_a"].id,
            category="system",
            event_type="system_notice",
            title="Test",
            message="Duplicate attempt",
            dedup_prefix="unique_test:1",
        )
        db.commit()
        rows = db.scalars(select(Notification)).all()
        assert len(rows) == 1


def test_rollback_prevents_orphan_notifications_and_activity(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    _client, sf, users = env
    with sf() as db:
        with patch.object(
            db,
            "commit",
            side_effect=OperationalError("COMMIT", {}, Exception("simulated")),
        ):
            with pytest.raises(OperationalError):
                ticket_service.create_ticket(
                    db,
                    TicketCreate(subject="Fail me", description="Should roll back."),
                    created_by_id=users["customer_a"].id,
                    actor_id=users["customer_a"].id,
                    actor_role="customer",
                )

    with sf() as db:
        assert db.scalars(select(Ticket)).all() == []
        assert db.scalars(select(Notification)).all() == []
        assert db.scalars(select(ActivityLog)).all() == []


def test_notifications_and_activity_require_auth(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, _sf, _users = env
    client.app.dependency_overrides.pop(get_current_active_user, None)
    assert client.get("/api/v1/notifications").status_code == 401
    assert client.get("/api/v1/notifications/unread-count").status_code == 401
    assert client.patch("/api/v1/notifications/1/read").status_code == 401
    assert client.post("/api/v1/notifications/read-all").status_code == 401
    assert client.get("/api/v1/activity").status_code == 401
