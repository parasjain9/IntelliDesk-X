from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.schemas.ticket import TicketCreate, TicketUpdate


def create_ticket(
    db: Session,
    payload: TicketCreate,
    *,
    created_by_id: int | None = None,
) -> Ticket:
    """Create and persist a new ticket record."""
    ticket = Ticket(**payload.model_dump(), created_by_id=created_by_id)
    db.add(ticket)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(ticket)
    return ticket


def get_ticket_by_id(db: Session, ticket_id: int) -> Ticket | None:
    """Return a single ticket by primary key, or None if not found."""
    return db.get(Ticket, ticket_id)


def get_tickets(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    status: str | None = None,
    priority: str | None = None,
    queue: str | None = None,
    created_by_id: int | None = None,
) -> list[Ticket]:
    """List tickets with pagination and optional status/priority/queue/owner filters."""
    statement = select(Ticket)

    if status is not None:
        statement = statement.where(Ticket.status == status)
    if priority is not None:
        statement = statement.where(Ticket.priority == priority)
    if queue is not None:
        statement = statement.where(Ticket.queue == queue)
    if created_by_id is not None:
        statement = statement.where(Ticket.created_by_id == created_by_id)

    statement = (
        statement.order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def update_ticket(
    db: Session,
    ticket_id: int,
    payload: TicketUpdate,
) -> Ticket | None:
    """Partially update an existing ticket, returning None if it does not exist."""
    ticket = get_ticket_by_id(db, ticket_id)
    if ticket is None:
        return None

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return ticket

    for field_name, field_value in updates.items():
        setattr(ticket, field_name, field_value)

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(ticket)
    return ticket


def delete_ticket(db: Session, ticket_id: int) -> bool:
    """Delete a ticket by primary key, returning False if it does not exist."""
    ticket = get_ticket_by_id(db, ticket_id)
    if ticket is None:
        return False

    db.delete(ticket)
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return True
