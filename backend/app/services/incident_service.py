from datetime import datetime, timezone

from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, selectinload

from app.models.incident import Incident
from app.models.ticket import Ticket
from app.schemas.incident import IncidentCreate, IncidentUpdate
from app.services import notification_service, ticket_service

_INCIDENT_STATUS_KEYS = ("open", "investigating", "resolved", "closed")
_INCIDENT_SEVERITY_KEYS = ("low", "medium", "high", "critical")


def _escape_like_pattern(raw: str) -> str:
    """Escape SQL LIKE wildcards so user search input is matched literally."""
    return raw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _apply_incident_filters(
    statement,
    *,
    status: str | None = None,
    severity: str | None = None,
    search: str | None = None,
):
    if status is not None:
        statement = statement.where(Incident.status == status)
    if severity is not None:
        statement = statement.where(Incident.severity == severity)
    if search is not None:
        cleaned = search.strip()
        if cleaned:
            pattern = f"%{_escape_like_pattern(cleaned)}%"
            statement = statement.where(
                or_(
                    Incident.title.ilike(pattern, escape="\\"),
                    Incident.description.ilike(pattern, escape="\\"),
                )
            )
    return statement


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


def create_incident(
    db: Session,
    payload: IncidentCreate,
    *,
    actor_id: int | None = None,
    actor_role: str | None = None,
) -> Incident:
    """Create and persist a new incident record with atomic activity/notifications."""
    data = payload.model_dump(exclude_none=False)
    # Let SQLAlchemy model defaults populate timestamps when omitted.
    if data.get("first_seen_at") is None:
        data.pop("first_seen_at", None)
    if data.get("last_seen_at") is None:
        data.pop("last_seen_at", None)

    incident = Incident(**data)
    db.add(incident)
    try:
        db.flush()
        notification_service.stage_incident_created_event(
            db,
            incident.id,
            title=incident.title,
            status=incident.status,
            severity=incident.severity,
            actor_id=actor_id,
            actor_role=actor_role,
            discovered=False,
        )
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
    search: str | None = None,
) -> list[Incident]:
    """List incidents with pagination and optional status/severity/search filters."""
    statement = _apply_incident_filters(
        select(Incident),
        status=status,
        severity=severity,
        search=search,
    )

    statement = (
        statement.order_by(Incident.last_seen_at.desc(), Incident.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def count_incidents(
    db: Session,
    *,
    status: str | None = None,
    severity: str | None = None,
    search: str | None = None,
) -> int:
    """Count incidents matching the supplied filters."""
    statement = _apply_incident_filters(
        select(func.count(Incident.id)),
        status=status,
        severity=severity,
        search=search,
    )
    return int(db.scalar(statement) or 0)


def get_incident_summary(db: Session) -> dict[str, object]:
    """Return aggregate incident counts grouped by status and severity."""
    status_counts: dict[str, int] = {key: 0 for key in _INCIDENT_STATUS_KEYS}
    total = 0
    for row_status, row_count in db.execute(
        select(Incident.status, func.count(Incident.id)).group_by(Incident.status)
    ).all():
        numeric = int(row_count)
        total += numeric
        if row_status in status_counts:
            status_counts[row_status] = numeric

    severity_counts: dict[str, int] = {key: 0 for key in _INCIDENT_SEVERITY_KEYS}
    unset_count = 0
    for row_severity, row_count in db.execute(
        select(Incident.severity, func.count(Incident.id)).group_by(Incident.severity)
    ).all():
        numeric = int(row_count)
        if row_severity is None:
            unset_count += numeric
        elif row_severity in severity_counts:
            severity_counts[row_severity] = numeric
        else:
            unset_count += numeric

    return {
        "total": total,
        **status_counts,
        "by_severity": {
            **severity_counts,
            "unset": unset_count,
        },
    }


def update_incident(
    db: Session,
    incident_id: int,
    payload: IncidentUpdate,
    *,
    actor_id: int | None = None,
    actor_role: str | None = None,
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

    changes: dict[str, tuple[object, object]] = {}
    for field_name, field_value in updates.items():
        previous_value = getattr(incident, field_name)
        if previous_value != field_value:
            changes[field_name] = (previous_value, field_value)
            setattr(incident, field_name, field_value)

    if not changes:
        return incident

    try:
        db.flush()
        notification_service.stage_incident_updated_events(
            db,
            incident.id,
            changes,
            actor_id=actor_id,
            actor_role=actor_role,
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(incident)
    return incident


def delete_incident(
    db: Session,
    incident_id: int,
    *,
    actor_id: int | None = None,
    actor_role: str | None = None,
) -> bool:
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
        notification_service.stage_incident_deleted_event(
            db,
            incident_id,
            actor_id=actor_id,
            actor_role=actor_role,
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
    *,
    actor_id: int | None = None,
    actor_role: str | None = None,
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
        db.flush()
        notification_service.stage_incident_ticket_link_event(
            db,
            incident_id=incident_id,
            ticket_id=ticket_id,
            assigned_agent_id=ticket.assigned_to_id,
            linked=True,
            actor_id=actor_id,
            actor_role=actor_role,
        )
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
    *,
    actor_id: int | None = None,
    actor_role: str | None = None,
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
        db.flush()
        notification_service.stage_incident_ticket_link_event(
            db,
            incident_id=incident_id,
            ticket_id=ticket_id,
            assigned_agent_id=ticket.assigned_to_id,
            linked=False,
            actor_id=actor_id,
            actor_role=actor_role,
        )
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
