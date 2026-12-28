from collections.abc import Generator

import pytest
from sqlalchemy import Engine, event, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import Base, create_db_engine, create_session_factory
from app.models import Incident, Ticket, User


@pytest.fixture
def sqlite_engine() -> Generator[Engine, None, None]:
    """Create an isolated SQLite in-memory engine with FK enforcement enabled."""
    engine = create_db_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def db_session(sqlite_engine: Engine) -> Generator[Session, None, None]:
    """Yield a fresh SQLAlchemy session bound to the in-memory test database."""
    session_factory = create_session_factory(sqlite_engine)
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


def test_all_three_tables_created(sqlite_engine: Engine) -> None:
    inspector = inspect(sqlite_engine)
    tables = set(inspector.get_table_names())
    assert {"users", "tickets", "incidents"}.issubset(tables)

    ticket_indexes = {idx["name"] for idx in inspector.get_indexes("tickets")}
    assert "ix_tickets_status" in ticket_indexes
    assert "ix_tickets_priority" in ticket_indexes
    assert "ix_tickets_queue" in ticket_indexes
    assert "ix_tickets_created_by_id" in ticket_indexes
    assert "ix_tickets_assigned_to_id" in ticket_indexes
    assert "ix_tickets_incident_id" in ticket_indexes


def test_user_creation_defaults(db_session: Session) -> None:
    user = User(
        full_name="Alice Customer",
        email="alice@example.com",
        role="customer",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.id is not None
    assert user.password_hash is None
    assert user.is_active is True
    assert user.role == "customer"
    assert user.created_at is not None
    assert user.updated_at is not None


def test_ticket_creation_defaults(db_session: Session) -> None:
    ticket = Ticket(
        subject="Login failure",
        description="Unable to sign in after password reset.",
    )
    db_session.add(ticket)
    db_session.commit()
    db_session.refresh(ticket)

    assert ticket.id is not None
    assert ticket.status == "open"
    assert ticket.priority is None
    assert ticket.queue is None
    assert ticket.created_by_id is None
    assert ticket.assigned_to_id is None
    assert ticket.incident_id is None
    assert ticket.created_at is not None
    assert ticket.updated_at is not None


def test_customer_and_agent_ticket_relationships(db_session: Session) -> None:
    customer = User(
        full_name="Bob Buyer",
        email="bob@example.com",
        role="customer",
    )
    agent = User(
        full_name="Cara Agent",
        email="cara@example.com",
        role="agent",
    )
    ticket_one = Ticket(
        subject="Billing discrepancy",
        description="Invoice shows duplicate charge.",
        created_by=customer,
        assigned_to=agent,
    )
    ticket_two = Ticket(
        subject="Account access",
        description="SSO login times out.",
        created_by=customer,
        assigned_to=agent,
    )

    db_session.add_all([customer, agent, ticket_one, ticket_two])
    db_session.commit()

    db_session.refresh(customer)
    db_session.refresh(agent)

    assert {t.subject for t in customer.created_tickets} == {
        "Billing discrepancy",
        "Account access",
    }
    assert customer.assigned_tickets == []

    assert {t.subject for t in agent.assigned_tickets} == {
        "Billing discrepancy",
        "Account access",
    }
    assert agent.created_tickets == []


def test_incident_ticket_relationship_and_optional_membership(
    db_session: Session,
) -> None:
    incident = Incident(
        title="EU API Latency Spike",
        description="Elevated p95 latency across EU endpoints.",
        severity="high",
        cluster_label=3,
    )
    linked_ticket_one = Ticket(
        subject="Slow API responses",
        description="Requests take >5 seconds.",
        incident=incident,
    )
    linked_ticket_two = Ticket(
        subject="Timeout on checkout",
        description="Checkout API returning 504.",
        incident=incident,
    )
    standalone_ticket = Ticket(
        subject="Question about pricing",
        description="Requesting annual plan quote.",
    )

    db_session.add_all(
        [incident, linked_ticket_one, linked_ticket_two, standalone_ticket]
    )
    db_session.commit()

    db_session.refresh(incident)
    db_session.refresh(standalone_ticket)

    assert incident.status == "open"
    assert len(incident.tickets) == 2
    assert {t.subject for t in incident.tickets} == {
        "Slow API responses",
        "Timeout on checkout",
    }
    assert standalone_ticket.incident is None


def test_deleting_user_or_incident_preserves_tickets(db_session: Session) -> None:
    customer = User(full_name="Dana", email="dana@example.com", role="customer")
    agent = User(full_name="Eli", email="eli@example.com", role="agent")
    incident = Incident(title="Outage")
    ticket = Ticket(
        subject="Service unavailable",
        description="503 on dashboard.",
        created_by=customer,
        assigned_to=agent,
        incident=incident,
    )
    db_session.add_all([customer, agent, incident, ticket])
    db_session.commit()
    ticket_id = ticket.id

    db_session.delete(customer)
    db_session.delete(agent)
    db_session.delete(incident)
    db_session.commit()

    db_session.expire_all()
    preserved = db_session.execute(
        select(Ticket).where(Ticket.id == ticket_id)
    ).scalar_one_or_none()
    assert preserved is not None
    assert preserved.created_by_id is None
    assert preserved.assigned_to_id is None
    assert preserved.incident_id is None


def test_foreign_key_constraint_enforced(db_session: Session) -> None:
    bad_ticket = Ticket(
        subject="Orphan FK",
        description="Points to non-existent user.",
        created_by_id=99999,
    )
    db_session.add(bad_ticket)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    bad_incident_ticket = Ticket(
        subject="Orphan incident FK",
        description="Points to non-existent incident.",
        incident_id=99999,
    )
    db_session.add(bad_incident_ticket)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_email_uniqueness_constraint(db_session: Session) -> None:
    first = User(full_name="User One", email="dup@example.com", role="customer")
    second = User(full_name="User Two", email="dup@example.com", role="agent")

    db_session.add(first)
    db_session.commit()

    db_session.add(second)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_role_check_constraint(db_session: Session) -> None:
    invalid_role_user = User(
        full_name="Invalid Role",
        email="invalid-role@example.com",
        role="superadmin",
    )
    db_session.add(invalid_role_user)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
