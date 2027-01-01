from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_role
from app.models.user import User
from app.schemas.auth import UserResponse
from app.schemas.user import (
    UserRoleLiteral,
    UserRoleUpdateRequest,
    UserStatusUpdateRequest,
)
from app.services import user_service
from app.services.user_service import (
    InvalidRoleError,
    SelfModificationError,
    UserNotFoundError,
)

router = APIRouter(prefix="/users", tags=["Users"])

_DATABASE_ERROR_DETAIL = "A database error occurred while processing the request."


@router.get(
    "",
    response_model=list[UserResponse],
    status_code=status.HTTP_200_OK,
)
def list_users(
    response: Response,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, alias="q", max_length=200),
    role: UserRoleLiteral | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    _current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    """List users with pagination, search, role, and status filters (admin only)."""
    try:
        total = user_service.count_users(
            db,
            search=search,
            role=role,
            is_active=is_active,
        )
        response.headers["X-Total-Count"] = str(total)
        return user_service.list_users(
            db,
            skip=skip,
            limit=limit,
            search=search,
            role=role,
            is_active=is_active,
        )
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def get_user(
    user_id: int,
    _current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Return a single user's non-sensitive account details (admin only)."""
    try:
        user = user_service.get_user_by_id(db, user_id)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found.",
        )
    return user


@router.patch(
    "/{user_id}/role",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def update_user_role(
    user_id: int,
    payload: UserRoleUpdateRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update a user's RBAC role (admin only; cannot demote self)."""
    try:
        return user_service.update_user_role(
            db,
            target_user_id=user_id,
            new_role=payload.role,
            actor=current_user,
        )
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except (SelfModificationError, InvalidRoleError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.patch(
    "/{user_id}/status",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def update_user_status(
    user_id: int,
    payload: UserStatusUpdateRequest,
    current_user: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Activate or deactivate a user account (admin only; cannot deactivate self)."""
    try:
        return user_service.update_user_status(
            db,
            target_user_id=user_id,
            is_active=payload.is_active,
            actor=current_user,
        )
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from None
    except SelfModificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from None
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None
