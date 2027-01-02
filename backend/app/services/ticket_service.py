from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.ticket import Ticket
from app.models.user import User
from app.schemas.ticket import TicketCreate, TicketUpdate
from app.services import notification_service


class TicketNotFoundError(Exception):
    """Raised when the requested ticket does not exist."""


class InvalidAssigneeError(Exception):
    """Raised when the target assignee is missing, inactive, or not an agent."""


class TicketAlreadyAssignedError(Exception):
    """Raised when an agent attempts to claim a ticket assigned to someone else."""

_TICKET_STATUS_KEYS = ("open", "in_progress", "resolved", "closed")


def _escape_like_pattern(raw: str) -> str:
    """Escape SQL LIKE wildcards so user input is matched literally."""
    return raw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _apply_ticket_filters(
    statement,
    *,
    status: str | None = None,
    priority: str | None = None,
    queue: str | None = None,
    search: str | None = None,
    created_by_id: int | None = None,
):
    if status is not None:
        statement = statement.where(Ticket.status == status)
    if priority is not None:
        statement = statement.where(Ticket.priority == priority)
    if queue is not None:
        statement = statement.where(Ticket.queue == queue)
    if created_by_id is not None:
        statement = statement.where(Ticket.created_by_id == created_by_id)
    if search is not None:
        cleaned = search.strip()
        if cleaned:
            pattern = f"%{_escape_like_pattern(cleaned)}%"
            statement = statement.where(
                or_(
                    Ticket.subject.ilike(pattern, escape="\\"),
                    Ticket.description.ilike(pattern, escape="\\"),
                )
            )
    return statement


def _ticket_with_relations(db: Session, ticket_id: int) -> Ticket | None:
    statement = (
        select(Ticket)
        .options(selectinload(Ticket.created_by), selectinload(Ticket.assigned_to))
        .where(Ticket.id == ticket_id)
    )
    return db.scalars(statement).one_or_none()


def create_ticket(
    db: Session,
    payload: TicketCreate,
    *,
    created_by_id: int | None = None,
    actor_id: int | None = None,
    actor_role: str | None = None,
) -> Ticket:
    """Create and persist a new ticket record with atomic activity/notifications."""
    ticket = Ticket(**payload.model_dump(), created_by_id=created_by_id)
    db.add(ticket)
    try:
        db.flush()
        notification_service.stage_ticket_created_event(
            db,
            ticket,
            actor_id=actor_id if actor_id is not None else created_by_id,
            actor_role=actor_role,
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return _ticket_with_relations(db, ticket.id) or ticket


def get_ticket_by_id(db: Session, ticket_id: int) -> Ticket | None:
    """Return a single ticket by primary key, or None if not found."""
    return _ticket_with_relations(db, ticket_id)


def get_tickets(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    status: str | None = None,
    priority: str | None = None,
    queue: str | None = None,
    search: str | None = None,
    created_by_id: int | None = None,
) -> list[Ticket]:
    """List tickets with pagination and optional status/priority/queue/search/owner filters."""
    statement = _apply_ticket_filters(
        select(Ticket).options(
            selectinload(Ticket.created_by),
            selectinload(Ticket.assigned_to),
        ),
        status=status,
        priority=priority,
        queue=queue,
        search=search,
        created_by_id=created_by_id,
    )

    statement = (
        statement.order_by(Ticket.created_at.desc(), Ticket.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def count_tickets(
    db: Session,
    *,
    status: str | None = None,
    priority: str | None = None,
    queue: str | None = None,
    search: str | None = None,
    created_by_id: int | None = None,
) -> int:
    """Count tickets matching the supplied filters."""
    statement = _apply_ticket_filters(
        select(func.count(Ticket.id)),
        status=status,
        priority=priority,
        queue=queue,
        search=search,
        created_by_id=created_by_id,
    )
    return int(db.scalar(statement) or 0)


def get_ticket_summary(
    db: Session,
    *,
    created_by_id: int | None = None,
) -> dict[str, int]:
    """Return aggregate ticket counts grouped by status."""
    statement = select(Ticket.status, func.count(Ticket.id)).group_by(Ticket.status)
    if created_by_id is not None:
        statement = statement.where(Ticket.created_by_id == created_by_id)

    counts: dict[str, int] = {key: 0 for key in _TICKET_STATUS_KEYS}
    total = 0
    for row_status, row_count in db.execute(statement).all():
        numeric_count = int(row_count)
        total += numeric_count
        if row_status in counts:
            counts[row_status] = numeric_count

    return {
        "total": total,
        **counts,
    }


def update_ticket(
    db: Session,
    ticket_id: int,
    payload: TicketUpdate,
    *,
    actor_id: int | None = None,
    actor_role: str | None = None,
) -> Ticket | None:
    """Partially update an existing ticket, returning None if it does not exist."""
    ticket = get_ticket_by_id(db, ticket_id)
    if ticket is None:
        return None

    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return ticket

    changes: dict[str, tuple[object, object]] = {}
    for field_name, field_value in updates.items():
        previous_value = getattr(ticket, field_name)
        if previous_value != field_value:
            changes[field_name] = (previous_value, field_value)
            setattr(ticket, field_name, field_value)

    if not changes:
        return ticket

    try:
        db.flush()
        notification_service.stage_ticket_updated_events(
            db,
            ticket,
            changes,
            actor_id=actor_id,
            actor_role=actor_role,
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return _ticket_with_relations(db, ticket.id) or ticket


def delete_ticket(
    db: Session,
    ticket_id: int,
    *,
    actor_id: int | None = None,
    actor_role: str | None = None,
) -> bool:
    """Delete a ticket by primary key, returning False if it does not exist."""
    ticket = get_ticket_by_id(db, ticket_id)
    if ticket is None:
        return False

    try:
        notification_service.stage_ticket_deleted_event(
            db,
            ticket_id,
            actor_id=actor_id,
            actor_role=actor_role,
        )
        db.delete(ticket)
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return True


def assign_ticket(
    db: Session,
    ticket_id: int,
    *,
    assigned_to_id: int | None,
    actor_id: int | None = None,
    actor_role: str | None = None,
) -> Ticket:
    """Assign, reassign, or unassign a ticket to an active agent.

    Preserves ticket status and all other fields. Skips notifications and
    activity logs when the assignment does not change.
    """
    ticket = db.scalars(
        select(Ticket).where(Ticket.id == ticket_id).with_for_update()
    ).one_or_none()
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")

    if assigned_to_id is not None:
        agent = db.get(User, assigned_to_id)
        if agent is None:
            raise InvalidAssigneeError("Selected agent does not exist.")
        if not agent.is_active:
            raise InvalidAssigneeError("Selected agent account is inactive.")
        if agent.role != "agent":
            raise InvalidAssigneeError("Tickets can only be assigned to users with the agent role.")

    previous_agent_id = ticket.assigned_to_id
    if previous_agent_id == assigned_to_id:
        return ticket

    ticket.assigned_to_id = assigned_to_id
    try:
        db.flush()
        notification_service.stage_ticket_assigned_event(
            db,
            ticket,
            previous_agent_id=previous_agent_id,
            new_agent_id=assigned_to_id,
            actor_id=actor_id,
            actor_role=actor_role,
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return _ticket_with_relations(db, ticket.id) or ticket


def claim_ticket(
    db: Session,
    ticket_id: int,
    *,
    agent: User,
) -> Ticket:
    """Allow an active support agent to atomically claim an unassigned ticket.

    Idempotent when already assigned to the same agent. Raises
    TicketAlreadyAssignedError if assigned to a different user.
    """
    ticket = db.scalars(
        select(Ticket).where(Ticket.id == ticket_id).with_for_update()
    ).one_or_none()
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")

    if ticket.assigned_to_id == agent.id:
        return _ticket_with_relations(db, ticket.id) or ticket

    if ticket.assigned_to_id is not None:
        raise TicketAlreadyAssignedError(
            "This ticket is already assigned to another agent."
        )

    ticket.assigned_to_id = agent.id
    try:
        db.flush()
        notification_service.stage_ticket_assigned_event(
            db,
            ticket,
            previous_agent_id=None,
            new_agent_id=agent.id,
            actor_id=agent.id,
            actor_role=agent.role,
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    return _ticket_with_relations(db, ticket.id) or ticket
