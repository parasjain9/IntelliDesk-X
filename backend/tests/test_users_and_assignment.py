from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.database import Base, create_db_engine, create_session_factory, get_db
from app.core.security import get_current_active_user
from app.main import create_app
from app.models.activity_log import ActivityLog
from app.models.notification import Notification
from app.models.user import User
from app.services.auth_service import hash_password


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
            full_name="Root Admin",
            email="admin-um@example.com",
            password_hash=hash_password("StrongPass123!"),
            role="admin",
            is_active=True,
        )
        agent_1 = User(
            full_name="Agent One",
            email="agent1@example.com",
            role="agent",
            is_active=True,
        )
        agent_2 = User(
            full_name="Agent Two",
            email="agent2@example.com",
            role="agent",
            is_active=True,
        )
        inactive_agent = User(
            full_name="Inactive Agent",
            email="inactive-agent@example.com",
            role="agent",
            is_active=False,
        )
        customer = User(
            full_name="Alice Customer",
            email="alice-um@example.com",
            role="customer",
            is_active=True,
        )
        seed.add_all([admin, agent_1, agent_2, inactive_agent, customer])
        seed.commit()
        for u in (admin, agent_1, agent_2, inactive_agent, customer):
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
        yield client, session_factory, {
            "admin": admin,
            "agent_1": agent_1,
            "agent_2": agent_2,
            "inactive_agent": inactive_agent,
            "customer": customer,
        }

    test_app.dependency_overrides.clear()
    engine.dispose()


def test_user_management_rbac_and_listing(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, _sf, users = env
    app = client.app

    # Unauthenticated -> 401
    app.dependency_overrides.pop(get_current_active_user, None)
    assert client.get("/api/v1/users").status_code == 401

    # Customer & Agent -> 403
    for role_key in ("customer", "agent_1"):
        app.dependency_overrides[get_current_active_user] = lambda u=users[role_key]: u
        assert client.get("/api/v1/users").status_code == 403
        assert client.get(f"/api/v1/users/{users['customer'].id}").status_code == 403
        assert (
            client.patch(
                f"/api/v1/users/{users['customer'].id}/role",
                json={"role": "admin"},
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/users/{users['customer'].id}/status",
                json={"is_active": False},
            ).status_code
            == 403
        )

    # Admin -> lists users with search, filters, X-Total-Count, no sensitive fields
    app.dependency_overrides[get_current_active_user] = lambda: users["admin"]
    res = client.get("/api/v1/users", params={"limit": 3})
    assert res.status_code == 200
    assert res.headers["X-Total-Count"] == "5"
    assert len(res.json()) == 3
    assert "password_hash" not in res.text
    assert "token_version" not in res.text

    active_agents = client.get(
        "/api/v1/users",
        params={"role": "agent", "is_active": True},
    )
    assert active_agents.status_code == 200
    assert active_agents.headers["X-Total-Count"] == "2"
    assert {u["full_name"] for u in active_agents.json()} == {"Agent One", "Agent Two"}

    search = client.get("/api/v1/users", params={"q": "alice"})
    assert search.status_code == 200
    assert [u["email"] for u in search.json()] == ["alice-um@example.com"]


def test_role_and_status_updates_and_self_protection(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, sf, users = env
    admin = users["admin"]
    customer = users["customer"]

    # Self-demotion & self-deactivation blocked
    assert (
        client.patch(f"/api/v1/users/{admin.id}/role", json={"role": "agent"}).status_code
        == 400
    )
    assert (
        client.patch(f"/api/v1/users/{admin.id}/status", json={"is_active": False}).status_code
        == 400
    )

    # Invalid role rejected with 422
    assert (
        client.patch(
            f"/api/v1/users/{customer.id}/role",
            json={"role": "superadmin"},
        ).status_code
        == 422
    )

    # Promote customer -> agent increments token_version and records activity
    promoted = client.patch(
        f"/api/v1/users/{customer.id}/role",
        json={"role": "agent"},
    )
    assert promoted.status_code == 200
    assert promoted.json()["role"] == "agent"

    with sf() as db:
        refreshed = db.get(User, customer.id)
        assert refreshed is not None
        assert refreshed.token_version == 1

    # Deactivate user increments token_version again
    deactivated = client.patch(
        f"/api/v1/users/{customer.id}/status",
        json={"is_active": False},
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    with sf() as db:
        refreshed = db.get(User, customer.id)
        assert refreshed is not None
        assert refreshed.token_version == 2
        actions = {a.action for a in db.scalars(select(ActivityLog)).all()}
        assert {"user_role_updated", "user_status_updated"}.issubset(actions)


def test_ticket_assignment_validation_events_and_noop(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, sf, users = env
    app = client.app

    # Create a ticket as customer
    app.dependency_overrides[get_current_active_user] = lambda: users["customer"]
    ticket = client.post(
        "/api/v1/tickets",
        json={"subject": "Need onboarding help", "description": "Setup SSO."},
    ).json()
    ticket_id = ticket["id"]

    # Customer cannot assign tickets
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_id}/assign",
            json={"assigned_to_id": users["agent_1"].id},
        ).status_code
        == 403
    )

    app.dependency_overrides[get_current_active_user] = lambda: users["admin"]

    # Rejects missing user, inactive agent, customer, and admin
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_id}/assign",
            json={"assigned_to_id": 999999},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_id}/assign",
            json={"assigned_to_id": users["inactive_agent"].id},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_id}/assign",
            json={"assigned_to_id": users["customer"].id},
        ).status_code
        == 400
    )
    assert (
        client.patch(
            f"/api/v1/tickets/{ticket_id}/assign",
            json={"assigned_to_id": users["admin"].id},
        ).status_code
        == 400
    )

    # Assign to agent_1 (preserves status=open)
    assigned = client.patch(
        f"/api/v1/tickets/{ticket_id}/assign",
        json={"assigned_to_id": users["agent_1"].id},
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned_to_id"] == users["agent_1"].id
    assert assigned.json()["status"] == "open"

    # No-op assignment creates ZERO extra notifications/activity
    with sf() as db:
        notif_count_before = len(db.scalars(select(Notification)).all())
        activity_count_before = len(db.scalars(select(ActivityLog)).all())

    noop = client.patch(
        f"/api/v1/tickets/{ticket_id}/assign",
        json={"assigned_to_id": users["agent_1"].id},
    )
    assert noop.status_code == 200

    with sf() as db:
        assert len(db.scalars(select(Notification)).all()) == notif_count_before
        assert len(db.scalars(select(ActivityLog)).all()) == activity_count_before

    # Reassign to agent_2 notifies both agent_2 and previous agent_1
    reassigned = client.patch(
        f"/api/v1/tickets/{ticket_id}/assign",
        json={"assigned_to_id": users["agent_2"].id},
    )
    assert reassigned.status_code == 200
    assert reassigned.json()["assigned_to_id"] == users["agent_2"].id

    # Unassign notifies agent_2 and sets assigned_to_id=None
    unassigned = client.patch(
        f"/api/v1/tickets/{ticket_id}/assign",
        json={"assigned_to_id": None},
    )
    assert unassigned.status_code == 200
    assert unassigned.json()["assigned_to_id"] is None

    with sf() as db:
        actions = [a.action for a in db.scalars(select(ActivityLog)).all()]
        assert "ticket_assigned" in actions
        assert "ticket_reassigned" in actions
        assert "ticket_unassigned" in actions

        agent_2_notifs = db.scalars(
            select(Notification).where(Notification.recipient_id == users["agent_2"].id)
        ).all()
        assert {n.event_type for n in agent_2_notifs} == {
            "ticket_assigned",
            "ticket_unassigned",
        }


def test_update_own_profile_full_name_only(
    env: tuple[TestClient, sessionmaker[Session], dict[str, User]],
) -> None:
    client, _sf, users = env
    client.app.dependency_overrides[get_current_active_user] = lambda: users["customer"]

    updated = client.patch(
        "/api/v1/auth/me",
        json={"full_name": "  Alice Updated  "},
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "Alice Updated"
    assert updated.json()["email"] == users["customer"].email
    assert updated.json()["role"] == "customer"

    blank = client.patch("/api/v1/auth/me", json={"full_name": "   "})
    assert blank.status_code == 422
