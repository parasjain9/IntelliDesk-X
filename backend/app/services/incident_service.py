from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.incident import Incident
from app.models.ticket import Ticket
from app.schemas.incident import IncidentCreate, IncidentUpdate
from app.services import ticket_service


class IncidentNotFoundError(Exception):
    """Raised when the requested incident does not exist."""


class TicketNotFoundError(Exception):
    """Raised when the requested ticket does not exist."""


class TicketAlreadyAssociatedError(Exception):
    """Raised when a ticket is already associated with an incident."""


class TicketNotAssociatedError(Exception):
    """Raised when a ticket is not linked to the specified incident."""


def _as_utc_comparable(value: datetime) -> datetime:
    """Normalize a datetime to naive UTC so cross-dialect comparisons are safe."""
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def create_incident(db: Session, payload: IncidentCreate) -> Incident:
    """Create and persist a new incident record."""
    data = payload.model_dump(exclude_none=False)
    # Let SQLAlchemy model defaults populate timestamps when omitted.
    if data.get("first_seen_at") is None:
        data.pop("first_seen_at", None)
    if data.get("last_seen_at") is None:
        data.pop("last_seen_at", None)

    incident = Incident(**data)
    db.add(incident)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(incident)
    return incident


def get_incident_by_id(
    db: Session,
    incident_id: int,
    *,
    include_tickets: bool = False,
) -> Incident | None:
    """Return a single incident by ID, optionally eager-loading its tickets."""
    if not include_tickets:
        return db.get(Incident, incident_id)

    statement = (
        select(Incident)
        .options(selectinload(Incident.tickets))
        .where(Incident.id == incident_id)
    )
    return db.scalars(statement).one_or_none()


def get_incidents(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    status: str | None = None,
    severity: str | None = None,
) -> list[Incident]:
    """List incidents with pagination and optional status/severity filters."""
    statement = select(Incident)

    if status is not None:
        statement = statement.where(Incident.status == status)
    if severity is not None:
        statement = statement.where(Incident.severity == severity)

    statement = (
        statement.order_by(Incident.last_seen_at.desc(), Incident.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def update_incident(
    db: Session,
    incident_id: int,
    payload: IncidentUpdate,
) -> Incident | None:
    """Partially update an existing incident, returning None if not found."""
    incident = get_incident_by_id(db, incident_id)
    if incident is None:
        return None

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return incident

    new_first_seen = updates.get("first_seen_at", incident.first_seen_at)
    new_last_seen = updates.get("last_seen_at", incident.last_seen_at)
    if _as_utc_comparable(new_last_seen) < _as_utc_comparable(new_first_seen):
        raise ValueError("last_seen_at cannot be earlier than first_seen_at.")

    for field_name, field_value in updates.items():
        setattr(incident, field_name, field_value)

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(incident)
    return incident


def delete_incident(db: Session, incident_id: int) -> bool:
    """Delete an incident while preserving all associated tickets (incident_id=NULL)."""
    incident = get_incident_by_id(db, incident_id)
    if incident is None:
        return False

    try:
        # Explicitly detach tickets inside the same transaction so historical
        # records are preserved on every database engine (including SQLite
        # connections without PRAGMA foreign_keys=ON).
        db.execute(
            update(Ticket)
            .where(Ticket.incident_id == incident_id)
            .values(incident_id=None)
        )
        db.delete(incident)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return True


def get_incident_tickets(
    db: Session,
    incident_id: int,
    *,
    skip: int = 0,
    limit: int = 20,
) -> list[Ticket] | None:
    """Return paginated tickets belonging to an incident, or None if missing."""
    incident = get_incident_by_id(db, incident_id)
    if incident is None:
        return None

    statement = (
        select(Ticket)
        .where(Ticket.incident_id == incident_id)
        .order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def associate_ticket(
    db: Session,
    incident_id: int,
    ticket_id: int,
) -> Ticket:
    """Associate an existing ticket with an incident."""
    incident = get_incident_by_id(db, incident_id)
    if incident is None:
        raise IncidentNotFoundError(f"Incident {incident_id} not found.")

    ticket = ticket_service.get_ticket_by_id(db, ticket_id)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")

    if ticket.incident_id == incident_id:
        raise TicketAlreadyAssociatedError(
            f"Ticket {ticket_id} is already associated with incident {incident_id}."
        )
    if ticket.incident_id is not None:
        raise TicketAlreadyAssociatedError(
            f"Ticket {ticket_id} is already associated with incident {ticket.incident_id}."
        )

    ticket.incident_id = incident_id
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(ticket)
    return ticket


def remove_ticket_from_incident(
    db: Session,
    incident_id: int,
    ticket_id: int,
) -> Ticket:
    """Detach a ticket from the specified incident without deleting the ticket."""
    incident = get_incident_by_id(db, incident_id)
    if incident is None:
        raise IncidentNotFoundError(f"Incident {incident_id} not found.")

    ticket = ticket_service.get_ticket_by_id(db, ticket_id)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")

    if ticket.incident_id != incident_id:
        raise TicketNotAssociatedError(
            f"Ticket {ticket_id} is not associated with incident {incident_id}."
        )

    ticket.incident_id = None
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(ticket)
    return ticket


def create_incident_for_tickets(
    db: Session,
    *,
    title: str,
    description: str | None,
    cluster_label: int,
    first_seen_at: datetime,
    last_seen_at: datetime,
    tickets: list[Ticket],
    commit: bool = True,
) -> Incident:
    """Create an incident and link unassigned tickets without committing if deferred."""
    incident = Incident(
        title=title,
        description=description,
        status="open",
        cluster_label=cluster_label,
        first_seen_at=first_seen_at,
        last_seen_at=last_seen_at,
    )
    db.add(incident)
    db.flush()

    for ticket in tickets:
        if ticket.incident_id is None:
            ticket.incident_id = incident.id

    if commit:
        try:
            db.commit()
        except SQLAlchemyError:
            db.rollback()
            raise
        db.refresh(incident)

    return incident
