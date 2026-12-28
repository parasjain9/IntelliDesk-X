from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_active_user, require_role
from app.models.user import User
from app.schemas.ticket import (
    TicketCreate,
    TicketPriority,
    TicketResponse,
    TicketStatus,
    TicketUpdate,
)
from app.services import ticket_service

router = APIRouter(prefix="/tickets", tags=["Tickets"])


@router.post(
    "",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_ticket(
    payload: TicketCreate,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Create a new customer support ticket owned by the authenticated user."""
    return ticket_service.create_ticket(
        db,
        payload,
        created_by_id=current_user.id,
    )


@router.get(
    "",
    response_model=list[TicketResponse],
    status_code=status.HTTP_200_OK,
)
def list_tickets(
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of records to return.",
    ),
    status_filter: TicketStatus | None = Query(
        default=None,
        alias="status",
        description="Filter tickets by status.",
    ),
    priority: TicketPriority | None = Query(
        default=None,
        description="Filter tickets by priority.",
    ),
    queue: str | None = Query(
        default=None,
        max_length=100,
        description="Filter tickets by queue.",
    ),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[TicketResponse]:
    """List support tickets (customers only see their own tickets)."""
    owner_filter = current_user.id if current_user.role == "customer" else None
    return ticket_service.get_tickets(
        db,
        skip=skip,
        limit=limit,
        status=status_filter,
        priority=priority,
        queue=queue,
        created_by_id=owner_filter,
    )


@router.get(
    "/{ticket_id}",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
)
def get_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Retrieve a single ticket by its ID (customers restricted to own tickets)."""
    ticket = ticket_service.get_ticket_by_id(db, ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found.",
        )
    if current_user.role == "customer" and ticket.created_by_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to view this ticket.",
        )
    return ticket


@router.patch(
    "/{ticket_id}",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
)
def update_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    current_user: User = Depends(require_role("agent", "admin")),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Partially update a ticket (agents restricted to assigned tickets)."""
    existing = ticket_service.get_ticket_by_id(db, ticket_id)
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found.",
        )
    if current_user.role == "agent" and existing.assigned_to_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Agents can only update tickets assigned to them.",
        )
    updated = ticket_service.update_ticket(db, ticket_id, payload)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found.",
        )
    return updated


@router.delete(
    "/{ticket_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_ticket(
    ticket_id: int,
    _current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an existing ticket (admin only)."""
    deleted = ticket_service.delete_ticket(db, ticket_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
