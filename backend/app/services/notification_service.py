from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.activity_log import ActivityLog
from app.models.notification import Notification
from app.models.ticket import Ticket
from app.models.user import User


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_active_user_ids_by_roles(db: Session, roles: tuple[str, ...]) -> list[int]:
    """Return active user IDs matching any of the supplied roles."""
    rows = db.scalars(
        select(User.id).where(User.is_active.is_(True), User.role.in_(roles))
    ).all()
    return [int(user_id) for user_id in rows]


def _stage_activity(
    db: Session,
    *,
    actor_id: int | None,
    actor_role: str | None,
    category: str,
    action: str,
    summary: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Stage an ActivityLog record inside a SAVEPOINT so failures stay isolated."""
    try:
        with db.begin_nested():
            db.add(
                ActivityLog(
                    actor_id=actor_id,
                    actor_role=actor_role,
                    category=category,
                    action=action,
                    summary=summary,
                    entity_type=entity_type,
                    entity_id=entity_id,
                    event_metadata=dict(metadata or {}),
                )
            )
            db.flush()
    except SQLAlchemyError:
        # Never corrupt the caller's core ticket/incident transaction.
        return


def _stage_notifications(
    db: Session,
    recipient_ids: Iterable[int | None],
    *,
    actor_id: int | None,
    category: str,
    event_type: str,
    title: str,
    message: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    dedup_prefix: str | None = None,
) -> None:
    """Stage user-scoped notifications inside SAVEPOINTs.

    - Excludes None recipient IDs and the acting user (no self-notifications).
    - Deduplicates recipients within the same event.
    - Respects dedup_key uniqueness without rolling back the core transaction.
    """
    unique_recipients: list[int] = []
    seen: set[int] = set()
    for recipient_id in recipient_ids:
        if recipient_id is None:
            continue
        rid = int(recipient_id)
        if actor_id is not None and rid == int(actor_id):
            continue
        if rid in seen:
            continue
        seen.add(rid)
        unique_recipients.append(rid)

    if not unique_recipients:
        return

    for rid in unique_recipients:
        dedup_key = f"{dedup_prefix}:u{rid}" if dedup_prefix else None
        try:
            with db.begin_nested():
                db.add(
                    Notification(
                        recipient_id=rid,
                        actor_id=actor_id,
                        category=category,
                        event_type=event_type,
                        title=title[:200],
                        message=message,
                        entity_type=entity_type,
                        entity_id=entity_id,
                        dedup_key=dedup_key[:160] if dedup_key else None,
                        is_read=False,
                    )
                )
                db.flush()
        except (IntegrityError, SQLAlchemyError):
            # Duplicate dedup_key or missing/deleted recipient must not fail core write.
            continue


def stage_ticket_created_event(
    db: Session,
    ticket: Ticket,
    *,
    actor_id: int | None,
    actor_role: str | None,
) -> None:
    """Record activity and notify admins when a new ticket is created."""
    _stage_activity(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        category="ticket",
        action="ticket_created",
        summary=f"Ticket #{ticket.id} created ({ticket.status}).",
        entity_type="ticket",
        entity_id=ticket.id,
        metadata={
            "status": ticket.status,
            "priority": ticket.priority,
            "queue": ticket.queue,
        },
    )
    admin_ids = get_active_user_ids_by_roles(db, ("admin",))
    _stage_notifications(
        db,
        admin_ids,
        actor_id=actor_id,
        category="ticket",
        event_type="ticket_created",
        title=f"New ticket #{ticket.id}",
        message=f"A new support ticket (#{ticket.id}) was submitted.",
        entity_type="ticket",
        entity_id=ticket.id,
        dedup_prefix=f"ticket_created:{ticket.id}",
    )


def stage_ticket_updated_events(
    db: Session,
    ticket: Ticket,
    changes: dict[str, tuple[Any, Any]],
    *,
    actor_id: int | None,
    actor_role: str | None,
) -> None:
    """Record activity & notify ticket owner/assignee only for actual changes."""
    if not changes:
        return

    changed_fields = sorted(changes.keys())
    metadata = {
        field: {"from": old, "to": new}
        for field, (old, new) in changes.items()
        if field in {"status", "priority", "queue"}
    }
    if "resolution" in changes:
        metadata["resolution_updated"] = True

    _stage_activity(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        category="ticket",
        action="ticket_updated",
        summary=f"Ticket #{ticket.id} updated ({', '.join(changed_fields)}).",
        entity_type="ticket",
        entity_id=ticket.id,
        metadata=metadata,
    )

    recipients = [ticket.created_by_id, ticket.assigned_to_id]
    if "status" in changes:
        old_status, new_status = changes["status"]
        _stage_notifications(
            db,
            recipients,
            actor_id=actor_id,
            category="ticket",
            event_type="ticket_status_changed",
            title=f"Ticket #{ticket.id} status changed",
            message=f"Ticket #{ticket.id} moved from {old_status} to {new_status}.",
            entity_type="ticket",
            entity_id=ticket.id,
        )
    if "priority" in changes:
        old_priority, new_priority = changes["priority"]
        _stage_notifications(
            db,
            recipients,
            actor_id=actor_id,
            category="ticket",
            event_type="ticket_priority_changed",
            title=f"Ticket #{ticket.id} priority changed",
            message=(
                f"Ticket #{ticket.id} priority updated from "
                f"{old_priority or 'unset'} to {new_priority or 'unset'}."
            ),
            entity_type="ticket",
            entity_id=ticket.id,
        )


def stage_ticket_deleted_event(
    db: Session,
    ticket_id: int,
    *,
    actor_id: int | None,
    actor_role: str | None,
) -> None:
    _stage_activity(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        category="ticket",
        action="ticket_deleted",
        summary=f"Ticket #{ticket_id} deleted.",
        entity_type="ticket",
        entity_id=ticket_id,
    )


def stage_ticket_assigned_event(
    db: Session,
    ticket: Ticket,
    *,
    previous_agent_id: int | None,
    new_agent_id: int | None,
    actor_id: int | None,
    actor_role: str | None,
) -> None:
    """Stage activity log and notifications for ticket assignment changes."""
    if previous_agent_id == new_agent_id:
        return

    if new_agent_id is None:
        action = "ticket_unassigned"
        summary = f"Ticket #{ticket.id} unassigned from agent #{previous_agent_id}."
    elif previous_agent_id is None:
        action = "ticket_assigned"
        summary = f"Ticket #{ticket.id} assigned to agent #{new_agent_id}."
    else:
        action = "ticket_reassigned"
        summary = (
            f"Ticket #{ticket.id} reassigned from agent #{previous_agent_id} "
            f"to agent #{new_agent_id}."
        )

    _stage_activity(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        category="ticket",
        action=action,
        summary=summary,
        entity_type="ticket",
        entity_id=ticket.id,
        metadata={
            "from_agent_id": previous_agent_id,
            "to_agent_id": new_agent_id,
        },
    )

    if new_agent_id is not None:
        _stage_notifications(
            db,
            [new_agent_id],
            actor_id=actor_id,
            category="ticket",
            event_type="ticket_assigned",
            title=f"Ticket #{ticket.id} assigned to you",
            message=f"You have been assigned to support ticket #{ticket.id}.",
            entity_type="ticket",
            entity_id=ticket.id,
        )
    if previous_agent_id is not None and previous_agent_id != new_agent_id:
        _stage_notifications(
            db,
            [previous_agent_id],
            actor_id=actor_id,
            category="ticket",
            event_type="ticket_unassigned",
            title=f"Ticket #{ticket.id} reassigned",
            message=(
                f"Ticket #{ticket.id} is no longer assigned to you."
                if new_agent_id is None
                else f"Ticket #{ticket.id} was reassigned to another agent."
            ),
            entity_type="ticket",
            entity_id=ticket.id,
        )


def stage_user_admin_activity(
    db: Session,
    *,
    action: str,
    summary: str,
    actor_id: int | None,
    actor_role: str | None,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Stage system activity for admin user-management actions (no PII/emails)."""
    _stage_activity(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        category="system",
        action=action,
        summary=summary,
        metadata=metadata,
    )


def stage_incident_created_event(
    db: Session,
    incident_id: int,
    *,
    title: str,
    status: str,
    severity: str | None,
    actor_id: int | None,
    actor_role: str | None,
    discovered: bool = False,
) -> None:
    action = "incident_discovered" if discovered else "incident_created"
    _stage_activity(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        category="incident",
        action=action,
        summary=(
            f"Incident #{incident_id} discovered via clustering."
            if discovered
            else f"Incident #{incident_id} created ({status})."
        ),
        entity_type="incident",
        entity_id=incident_id,
        metadata={"status": status, "severity": severity, "discovered": discovered},
    )
    staff_ids = get_active_user_ids_by_roles(db, ("agent", "admin"))
    _stage_notifications(
        db,
        staff_ids,
        actor_id=actor_id,
        category="incident",
        event_type=action,
        title=f"Incident #{incident_id} {'discovered' if discovered else 'created'}",
        message=f"Incident #{incident_id}: {title[:120]} ({status}).",
        entity_type="incident",
        entity_id=incident_id,
        dedup_prefix=f"{action}:{incident_id}",
    )


def stage_incident_updated_events(
    db: Session,
    incident_id: int,
    changes: dict[str, tuple[Any, Any]],
    *,
    actor_id: int | None,
    actor_role: str | None,
) -> None:
    if not changes:
        return

    changed_fields = sorted(changes.keys())
    metadata = {
        field: {"from": str(old) if old is not None else None, "to": str(new) if new is not None else None}
        for field, (old, new) in changes.items()
        if field in {"status", "severity", "cluster_label"}
    }
    _stage_activity(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        category="incident",
        action="incident_updated",
        summary=f"Incident #{incident_id} updated ({', '.join(changed_fields)}).",
        entity_type="incident",
        entity_id=incident_id,
        metadata=metadata,
    )

    staff_ids = get_active_user_ids_by_roles(db, ("agent", "admin"))
    if "status" in changes:
        old_status, new_status = changes["status"]
        _stage_notifications(
            db,
            staff_ids,
            actor_id=actor_id,
            category="incident",
            event_type="incident_status_changed",
            title=f"Incident #{incident_id} status changed",
            message=f"Incident #{incident_id} moved from {old_status} to {new_status}.",
            entity_type="incident",
            entity_id=incident_id,
        )
    if "severity" in changes:
        old_sev, new_sev = changes["severity"]
        _stage_notifications(
            db,
            staff_ids,
            actor_id=actor_id,
            category="incident",
            event_type="incident_severity_changed",
            title=f"Incident #{incident_id} severity changed",
            message=(
                f"Incident #{incident_id} severity changed from "
                f"{old_sev or 'unset'} to {new_sev or 'unset'}."
            ),
            entity_type="incident",
            entity_id=incident_id,
        )


def stage_incident_ticket_link_event(
    db: Session,
    *,
    incident_id: int,
    ticket_id: int,
    assigned_agent_id: int | None,
    linked: bool,
    actor_id: int | None,
    actor_role: str | None,
) -> None:
    action = "incident_ticket_linked" if linked else "incident_ticket_unlinked"
    verb = "linked to" if linked else "unlinked from"
    _stage_activity(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        category="incident",
        action=action,
        summary=f"Ticket #{ticket_id} {verb} incident #{incident_id}.",
        entity_type="incident",
        entity_id=incident_id,
        metadata={"ticket_id": ticket_id},
    )
    # Only notify internal staff (assigned agent + admins); never expose incidents to customers.
    recipients = [assigned_agent_id, *get_active_user_ids_by_roles(db, ("admin",))]
    _stage_notifications(
        db,
        recipients,
        actor_id=actor_id,
        category="incident",
        event_type=action,
        title=f"Ticket #{ticket_id} {verb} incident #{incident_id}",
        message=f"Ticket #{ticket_id} was {verb} incident #{incident_id}.",
        entity_type="incident",
        entity_id=incident_id,
    )


def stage_incident_deleted_event(
    db: Session,
    incident_id: int,
    *,
    actor_id: int | None,
    actor_role: str | None,
) -> None:
    _stage_activity(
        db,
        actor_id=actor_id,
        actor_role=actor_role,
        category="incident",
        action="incident_deleted",
        summary=f"Incident #{incident_id} deleted (linked tickets preserved).",
        entity_type="incident",
        entity_id=incident_id,
    )


# ---------------------------------------------------------------------------
# Query & state management helpers
# ---------------------------------------------------------------------------


def _apply_notification_filters(
    statement,
    *,
    recipient_id: int,
    unread_only: bool = False,
    category: str | None = None,
):
    statement = statement.where(Notification.recipient_id == recipient_id)
    if unread_only:
        statement = statement.where(Notification.is_read.is_(False))
    if category is not None:
        statement = statement.where(Notification.category == category)
    return statement


def list_user_notifications(
    db: Session,
    *,
    recipient_id: int,
    skip: int = 0,
    limit: int = 20,
    unread_only: bool = False,
    category: str | None = None,
) -> list[Notification]:
    statement = _apply_notification_filters(
        select(Notification),
        recipient_id=recipient_id,
        unread_only=unread_only,
        category=category,
    )
    statement = (
        statement.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def count_user_notifications(
    db: Session,
    *,
    recipient_id: int,
    unread_only: bool = False,
    category: str | None = None,
) -> int:
    statement = _apply_notification_filters(
        select(func.count(Notification.id)),
        recipient_id=recipient_id,
        unread_only=unread_only,
        category=category,
    )
    return int(db.scalar(statement) or 0)


def count_unread_notifications(db: Session, *, recipient_id: int) -> int:
    return count_user_notifications(db, recipient_id=recipient_id, unread_only=True)


def mark_notification_read(
    db: Session,
    *,
    notification_id: int,
    recipient_id: int,
) -> Notification | None:
    """Mark a single notification owned by recipient_id as read."""
    notification = db.scalars(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.recipient_id == recipient_id,
        )
    ).one_or_none()
    if notification is None:
        return None

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = _utcnow()
        try:
            db.commit()
        except SQLAlchemyError:
            db.rollback()
            raise
        db.refresh(notification)
    return notification


def mark_all_notifications_read(db: Session, *, recipient_id: int) -> int:
    """Mark all unread notifications owned by recipient_id as read."""
    try:
        result = db.execute(
            update(Notification)
            .where(
                Notification.recipient_id == recipient_id,
                Notification.is_read.is_(False),
            )
            .values(is_read=True, read_at=_utcnow())
        )
        db.commit()
        return int(result.rowcount or 0)
    except SQLAlchemyError:
        db.rollback()
        raise


def _apply_activity_filters(
    statement,
    *,
    category: str | None = None,
    entity_type: str | None = None,
    owner_customer_id: int | None = None,
):
    if owner_customer_id is not None:
        owned_ticket_ids = select(Ticket.id).where(
            Ticket.created_by_id == owner_customer_id
        )
        statement = statement.where(
            ActivityLog.entity_type == "ticket",
            ActivityLog.entity_id.in_(owned_ticket_ids),
        )
    if category is not None:
        statement = statement.where(ActivityLog.category == category)
    if entity_type is not None:
        statement = statement.where(ActivityLog.entity_type == entity_type)
    return statement


def list_activity_logs(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    category: str | None = None,
    entity_type: str | None = None,
    owner_customer_id: int | None = None,
) -> list[ActivityLog]:
    statement = _apply_activity_filters(
        select(ActivityLog),
        category=category,
        entity_type=entity_type,
        owner_customer_id=owner_customer_id,
    )
    statement = (
        statement.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def count_activity_logs(
    db: Session,
    *,
    category: str | None = None,
    entity_type: str | None = None,
    owner_customer_id: int | None = None,
) -> int:
    statement = _apply_activity_filters(
        select(func.count(ActivityLog.id)),
        category=category,
        entity_type=entity_type,
        owner_customer_id=owner_customer_id,
    )
    return int(db.scalar(statement) or 0)
