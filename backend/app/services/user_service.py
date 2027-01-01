from datetime import datetime, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.user import USER_ROLES, User
from app.services import notification_service


class UserNotFoundError(Exception):
    """Raised when the requested user account does not exist."""


class SelfModificationError(Exception):
    """Raised when an administrator tries to demote or deactivate themselves."""


class InvalidRoleError(Exception):
    """Raised when an unsupported role transition is requested."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _escape_like_pattern(raw: str) -> str:
    return raw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _apply_user_filters(
    statement,
    *,
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
):
    if role is not None:
        statement = statement.where(User.role == role)
    if is_active is not None:
        statement = statement.where(User.is_active.is_(is_active))
    if search is not None:
        cleaned = search.strip()
        if cleaned:
            pattern = f"%{_escape_like_pattern(cleaned)}%"
            statement = statement.where(
                or_(
                    User.full_name.ilike(pattern, escape="\\"),
                    User.email.ilike(pattern, escape="\\"),
                )
            )
    return statement


def list_users(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
) -> list[User]:
    statement = _apply_user_filters(
        select(User),
        search=search,
        role=role,
        is_active=is_active,
    )
    statement = (
        statement.order_by(User.created_at.desc(), User.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(statement).all())


def count_users(
    db: Session,
    *,
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
) -> int:
    statement = _apply_user_filters(
        select(func.count(User.id)),
        search=search,
        role=role,
        is_active=is_active,
    )
    return int(db.scalar(statement) or 0)


def get_user_by_id(db: Session, user_id: int) -> User | None:
    return db.get(User, user_id)


def update_user_role(
    db: Session,
    *,
    target_user_id: int,
    new_role: str,
    actor: User,
) -> User:
    if new_role not in USER_ROLES:
        raise InvalidRoleError(f"Unsupported role '{new_role}'.")

    target = db.scalars(
        select(User).where(User.id == target_user_id).with_for_update()
    ).one_or_none()
    if target is None:
        raise UserNotFoundError(f"User {target_user_id} not found.")

    if target.id == actor.id and new_role != "admin":
        raise SelfModificationError("Administrators cannot demote their own account.")

    old_role = target.role
    if old_role == new_role:
        return target

    now = _utcnow()
    target.role = new_role
    # Force re-authentication when privileges change.
    target.token_version = int(target.token_version or 0) + 1
    target.updated_at = now

    try:
        db.flush()
        notification_service.stage_user_admin_activity(
            db,
            action="user_role_updated",
            summary=f"User #{target.id} role changed from {old_role} to {new_role}.",
            actor_id=actor.id,
            actor_role=actor.role,
            metadata={"target_user_id": target.id, "from": old_role, "to": new_role},
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(target)
    return target


def update_user_status(
    db: Session,
    *,
    target_user_id: int,
    is_active: bool,
    actor: User,
) -> User:
    target = db.scalars(
        select(User).where(User.id == target_user_id).with_for_update()
    ).one_or_none()
    if target is None:
        raise UserNotFoundError(f"User {target_user_id} not found.")

    if target.id == actor.id and not is_active:
        raise SelfModificationError("Administrators cannot deactivate their own account.")

    old_active = bool(target.is_active)
    if old_active == is_active:
        return target

    now = _utcnow()
    target.is_active = is_active
    if not is_active:
        # Immediately revoke active sessions when an account is deactivated.
        target.token_version = int(target.token_version or 0) + 1
    target.updated_at = now

    state_label = "activated" if is_active else "deactivated"
    try:
        db.flush()
        notification_service.stage_user_admin_activity(
            db,
            action="user_status_updated",
            summary=f"User #{target.id} account {state_label}.",
            actor_id=actor.id,
            actor_role=actor.role,
            metadata={"target_user_id": target.id, "is_active": is_active},
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(target)
    return target


def update_own_profile(
    db: Session,
    *,
    user_id: int,
    full_name: str,
) -> User:
    user = db.scalars(
        select(User).where(User.id == user_id).with_for_update()
    ).one_or_none()
    if user is None:
        raise UserNotFoundError("User account not found.")

    cleaned = full_name.strip()
    if user.full_name == cleaned:
        return user

    user.full_name = cleaned
    user.updated_at = _utcnow()
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(user)
    return user
