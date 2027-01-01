from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_active_user
from app.models.user import User
from app.schemas.notification import (
    ActivityLogResponse,
    MarkAllReadResponse,
    NotificationCategory,
    NotificationEntityType,
    NotificationResponse,
    UnreadCountResponse,
)
from app.services import notification_service

notifications_router = APIRouter(prefix="/notifications", tags=["Notifications"])
activity_router = APIRouter(prefix="/activity", tags=["Activity"])

_DATABASE_ERROR_DETAIL = "A database error occurred while processing the request."


@notifications_router.get(
    "",
    response_model=list[NotificationResponse],
    status_code=status.HTTP_200_OK,
)
def list_notifications(
    response: Response,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    unread_only: bool = Query(default=False),
    category: NotificationCategory | None = Query(default=None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[NotificationResponse]:
    """List notifications scoped strictly to the authenticated user."""
    try:
        total = notification_service.count_user_notifications(
            db,
            recipient_id=current_user.id,
            unread_only=unread_only,
            category=category,
        )
        response.headers["X-Total-Count"] = str(total)
        return notification_service.list_user_notifications(
            db,
            recipient_id=current_user.id,
            skip=skip,
            limit=limit,
            unread_only=unread_only,
            category=category,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@notifications_router.get(
    "/unread-count",
    response_model=UnreadCountResponse,
    status_code=status.HTTP_200_OK,
)
def get_unread_count(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UnreadCountResponse:
    """Return unread notification count for the authenticated user."""
    try:
        count = notification_service.count_unread_notifications(
            db,
            recipient_id=current_user.id,
        )
        return UnreadCountResponse(unread_count=count)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@notifications_router.patch(
    "/{notification_id}/read",
    response_model=NotificationResponse,
    status_code=status.HTTP_200_OK,
)
def mark_read(
    notification_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> NotificationResponse:
    """Mark a single notification owned by the authenticated user as read."""
    try:
        notification = notification_service.mark_notification_read(
            db,
            notification_id=notification_id,
            recipient_id=current_user.id,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )
    return notification


@notifications_router.post(
    "/read-all",
    response_model=MarkAllReadResponse,
    status_code=status.HTTP_200_OK,
)
def mark_all_read(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> MarkAllReadResponse:
    """Mark all unread notifications for the authenticated user as read."""
    try:
        updated_count = notification_service.mark_all_notifications_read(
            db,
            recipient_id=current_user.id,
        )
        return MarkAllReadResponse(updated_count=updated_count)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@activity_router.get(
    "",
    response_model=list[ActivityLogResponse],
    status_code=status.HTTP_200_OK,
)
def list_activity(
    response: Response,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    category: NotificationCategory | None = Query(default=None),
    entity_type: NotificationEntityType | None = Query(default=None),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> list[ActivityLogResponse]:
    """List activity history (customers restricted to their own ticket events)."""
    owner_customer_id = current_user.id if current_user.role == "customer" else None
    try:
        total = notification_service.count_activity_logs(
            db,
            category=category,
            entity_type=entity_type,
            owner_customer_id=owner_customer_id,
        )
        response.headers["X-Total-Count"] = str(total)
        return notification_service.list_activity_logs(
            db,
            skip=skip,
            limit=limit,
            category=category,
            entity_type=entity_type,
            owner_customer_id=owner_customer_id,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None
