from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_active_user, require_role
from app.models.user import User
from app.schemas.ticket import (
    TicketAssignRequest,
    TicketCreate,
    TicketPriority,
    TicketResponse,
    TicketStatus,
    TicketSummaryResponse,
    TicketUpdate,
)
from app.services import ticket_service
from app.services.ticket_service import (
    InvalidAssigneeError,
    TicketAlreadyAssignedError,
    TicketNotFoundError,
)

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
        actor_id=current_user.id,
        actor_role=current_user.role,
    )


@router.get(
    "",
    response_model=list[TicketResponse],
    status_code=status.HTTP_200_OK,
)
def list_tickets(
    response: Response,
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
    search: str | None = Query(
        default=None,
        alias="q",
        max_length=200,
        description="Case-insensitive search across ticket subject and description.",
    ),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[TicketResponse]:
    """List support tickets (customers only see their own tickets)."""
    owner_filter = current_user.id if current_user.role == "customer" else None
    total = ticket_service.count_tickets(
        db,
        status=status_filter,
        priority=priority,
        queue=queue,
        search=search,
        created_by_id=owner_filter,
    )
    response.headers["X-Total-Count"] = str(total)
    return ticket_service.get_tickets(
        db,
        skip=skip,
        limit=limit,
        status=status_filter,
        priority=priority,
        queue=queue,
        search=search,
        created_by_id=owner_filter,
    )


@router.get(
    "/summary",
    response_model=TicketSummaryResponse,
    status_code=status.HTTP_200_OK,
)
def get_ticket_summary(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> TicketSummaryResponse:
    """Return ticket status counts scoped to the authenticated user's visibility."""
    owner_filter = current_user.id if current_user.role == "customer" else None
    return TicketSummaryResponse(
        **ticket_service.get_ticket_summary(db, created_by_id=owner_filter)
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
    updated = ticket_service.update_ticket(
        db,
        ticket_id,
        payload,
        actor_id=current_user.id,
        actor_role=current_user.role,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found.",
        )
    return updated


@router.post(
    "/{ticket_id}/claim",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
)
def claim_ticket(
    ticket_id: int,
    current_user: User = Depends(require_role("agent")),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Allow an active support agent to claim an unassigned ticket."""
    try:
        return ticket_service.claim_ticket(db, ticket_id, agent=current_user)
    except TicketNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except TicketAlreadyAssignedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None


@router.patch(
    "/{ticket_id}/assign",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
)
def assign_ticket(
    ticket_id: int,
    payload: TicketAssignRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Assign, reassign, or unassign a ticket to an active agent (admin only)."""
    try:
        return ticket_service.assign_ticket(
            db,
            ticket_id,
            assigned_to_id=payload.assigned_to_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
    except TicketNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except InvalidAssigneeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from None


@router.delete(
    "/{ticket_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_ticket(
    ticket_id: int,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an existing ticket (admin only)."""
    deleted = ticket_service.delete_ticket(
        db,
        ticket_id,
        actor_id=current_user.id,
        actor_role=current_user.role,
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket {ticket_id} not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
