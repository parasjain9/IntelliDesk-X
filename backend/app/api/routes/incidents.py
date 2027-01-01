from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_role
from app.models.user import User
from app.schemas.incident import (
    DiscoveredIncidentSummary,
    IncidentCreate,
    IncidentDetailResponse,
    IncidentDiscoveryRequest,
    IncidentDiscoveryResponse,
    IncidentResponse,
    IncidentSeverity,
    IncidentStatus,
    IncidentSummaryResponse,
    IncidentUpdate,
)
from app.schemas.ticket import TicketResponse
from app.services import incident_service
from app.services.incident_service import (
    IncidentNotFoundError,
    TicketAlreadyAssociatedError,
    TicketNotAssociatedError,
    TicketNotFoundError,
)
from app.services.ml.incident_discovery import (
    IncidentDiscoveryError,
    IncidentDiscoveryModelError,
    IncidentDiscoveryService,
    get_incident_discovery_service,
)

router = APIRouter(prefix="/incidents", tags=["Incidents"])

_DATABASE_ERROR_DETAIL = "A database error occurred while processing the request."


@router.post(
    "",
    response_model=IncidentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_incident(
    payload: IncidentCreate,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> IncidentResponse:
    """Create a new incident."""
    try:
        return incident_service.create_incident(
            db,
            payload,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.get(
    "",
    response_model=list[IncidentResponse],
    status_code=status.HTTP_200_OK,
)
def list_incidents(
    response: Response,
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of records to return.",
    ),
    status_filter: IncidentStatus | None = Query(
        default=None,
        alias="status",
        description="Filter incidents by status.",
    ),
    severity: IncidentSeverity | None = Query(
        default=None,
        description="Filter incidents by severity.",
    ),
    search: str | None = Query(
        default=None,
        alias="q",
        max_length=200,
        description="Case-insensitive search across incident title and description.",
    ),
    _current_user: User = Depends(require_role("agent", "admin")),
    db: Session = Depends(get_db),
) -> list[IncidentResponse]:
    """List incidents with pagination and optional status/severity/search filters."""
    try:
        total = incident_service.count_incidents(
            db,
            status=status_filter,
            severity=severity,
            search=search,
        )
        response.headers["X-Total-Count"] = str(total)
        return incident_service.get_incidents(
            db,
            skip=skip,
            limit=limit,
            status=status_filter,
            severity=severity,
            search=search,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.get(
    "/summary",
    response_model=IncidentSummaryResponse,
    status_code=status.HTTP_200_OK,
)
def get_incident_summary(
    _current_user: User = Depends(require_role("agent", "admin")),
    db: Session = Depends(get_db),
) -> IncidentSummaryResponse:
    """Return aggregate incident status and severity counts (agent/admin only)."""
    try:
        return IncidentSummaryResponse(**incident_service.get_incident_summary(db))
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.post(
    "/discover",
    response_model=IncidentDiscoveryResponse,
    status_code=status.HTTP_200_OK,
)
def discover_incidents(
    payload: IncidentDiscoveryRequest = Body(default_factory=IncidentDiscoveryRequest),
    _current_user: User = Depends(require_role("admin")),
    discovery_service: IncidentDiscoveryService = Depends(
        get_incident_discovery_service
    ),
    db: Session = Depends(get_db),
) -> IncidentDiscoveryResponse:
    """Cluster unassigned tickets via DBSCAN and create incidents (admin only)."""
    try:
        result = discovery_service.discover_incidents(
            db,
            eps=payload.eps,
            min_samples=payload.min_samples,
            min_cluster_size=payload.min_cluster_size,
        )
    except IncidentDiscoveryModelError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Incident discovery embedding model could not be loaded.",
        ) from None
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid incident discovery parameters.",
        ) from None
    except (IncidentDiscoveryError, SQLAlchemyError):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Incident discovery failed.",
        ) from None

    return IncidentDiscoveryResponse(
        tickets_processed=result.tickets_processed,
        clusters_discovered=result.clusters_discovered,
        incidents_created=result.incidents_created,
        noise_ticket_count=result.noise_ticket_count,
        eps=result.eps,
        min_samples=result.min_samples,
        min_cluster_size=result.min_cluster_size,
        model_name=result.model_name,
        incidents=[
            DiscoveredIncidentSummary(
                incident_id=item.incident_id,
                cluster_label=item.cluster_label,
                title=item.title,
                ticket_count=item.ticket_count,
                ticket_ids=item.ticket_ids,
            )
            for item in result.incidents
        ],
    )


@router.get(
    "/{incident_id}",
    response_model=IncidentDetailResponse,
    status_code=status.HTTP_200_OK,
)
def get_incident(
    incident_id: int,
    _current_user: User = Depends(require_role("agent", "admin")),
    db: Session = Depends(get_db),
) -> IncidentDetailResponse:
    """Retrieve a single incident and its associated tickets."""
    try:
        incident = incident_service.get_incident_by_id(
            db,
            incident_id,
            include_tickets=True,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    if incident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident {incident_id} not found.",
        )
    return incident


@router.patch(
    "/{incident_id}",
    response_model=IncidentResponse,
    status_code=status.HTTP_200_OK,
)
def update_incident(
    incident_id: int,
    payload: IncidentUpdate,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> IncidentResponse:
    """Partially update an existing incident."""
    try:
        incident = incident_service.update_incident(
            db,
            incident_id,
            payload,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    if incident is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident {incident_id} not found.",
        )
    return incident


@router.delete(
    "/{incident_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_incident(
    incident_id: int,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an incident while preserving its associated tickets."""
    try:
        deleted = incident_service.delete_incident(
            db,
            incident_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident {incident_id} not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/{incident_id}/tickets",
    response_model=list[TicketResponse],
    status_code=status.HTTP_200_OK,
)
def list_incident_tickets(
    incident_id: int,
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of records to return.",
    ),
    _current_user: User = Depends(require_role("agent", "admin")),
    db: Session = Depends(get_db),
) -> list[TicketResponse]:
    """List paginated tickets associated with an incident."""
    try:
        tickets = incident_service.get_incident_tickets(
            db,
            incident_id,
            skip=skip,
            limit=limit,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    if tickets is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident {incident_id} not found.",
        )
    return tickets


@router.post(
    "/{incident_id}/tickets/{ticket_id}",
    response_model=TicketResponse,
    status_code=status.HTTP_200_OK,
)
def associate_ticket_with_incident(
    incident_id: int,
    ticket_id: int,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> TicketResponse:
    """Associate an existing ticket with an incident."""
    try:
        return incident_service.associate_ticket(
            db,
            incident_id,
            ticket_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
    except (IncidentNotFoundError, TicketNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except TicketAlreadyAssociatedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.delete(
    "/{incident_id}/tickets/{ticket_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_ticket_from_incident(
    incident_id: int,
    ticket_id: int,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> Response:
    """Remove a ticket's association with an incident without deleting the ticket."""
    try:
        incident_service.remove_ticket_from_incident(
            db,
            incident_id,
            ticket_id,
            actor_id=current_user.id,
            actor_role=current_user.role,
        )
    except (
        IncidentNotFoundError,
        TicketNotFoundError,
        TicketNotAssociatedError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    return Response(status_code=status.HTTP_204_NO_CONTENT)
