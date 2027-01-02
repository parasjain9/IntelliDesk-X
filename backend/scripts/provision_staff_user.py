"""Secure CLI utility to provision or promote IntelliDesk X staff accounts.

Never hardcodes credentials, never logs passwords, and never exposes role
selection in public registration.

Usage (PowerShell/bash — supply secrets strictly via environment variables):

    cd backend
    STAFF_EMAIL="agent@yourcompany.com" \
    STAFF_FULL_NAME="Support Agent" \
    STAFF_PASSWORD="<strong-password>" \
    STAFF_ROLE="agent" \
    python -m scripts.provision_staff_user

To promote an existing verified account's role without touching its password:

    STAFF_EMAIL="existing@yourcompany.com" \
    STAFF_ROLE="agent" \
    python -m scripts.provision_staff_user --promote-existing
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import os
import re
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import create_db_engine, create_session_factory
from app.models.user import User
from app.services.auth_service import hash_password

_ALLOWED_STAFF_ROLES = ("agent", "admin")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MIN_PASSWORD_LENGTH = 8


class ProvisioningError(ValueError):
    """Raised when staff provisioning inputs or account state are invalid."""


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def validate_staff_email(raw: str | None) -> str:
    email = (raw or "").strip().lower()
    if not email or not _EMAIL_RE.match(email):
        raise ProvisioningError("STAFF_EMAIL must be a valid email address.")
    return email


def validate_staff_role(raw: str | None) -> str:
    role = (raw or "agent").strip().lower()
    if role not in _ALLOWED_STAFF_ROLES:
        raise ProvisioningError(
            "STAFF_ROLE must be 'agent' or 'admin'. Public 'customer' accounts use registration."
        )
    return role


def validate_staff_password(raw: str | None) -> str:
    password = raw or ""
    if len(password) < _MIN_PASSWORD_LENGTH or not password.strip():
        raise ProvisioningError(
            f"STAFF_PASSWORD must be at least {_MIN_PASSWORD_LENGTH} non-whitespace characters."
        )
    return password


def provision_staff_user(
    db: Session,
    *,
    email: str,
    role: str = "agent",
    full_name: str | None = None,
    password: str | None = None,
    promote_existing: bool = False,
) -> tuple[User, str]:
    """Create a new verified staff user or explicitly promote an existing user.

    Returns `(user, action)` where action is `'created'`, `'promoted'`, or `'unchanged'`.
    Never logs or returns plaintext passwords or hashes.
    """
    normalized_email = validate_staff_email(email)
    normalized_role = validate_staff_role(role)

    existing = db.scalars(
        select(User).where(User.email == normalized_email)
    ).one_or_none()

    if existing is not None:
        if not promote_existing:
            raise ProvisioningError(
                f"Account '{normalized_email}' already exists (role={existing.role}). "
                "Pass --promote-existing to update its role without changing its password."
            )
        if existing.role == normalized_role and existing.is_active:
            return existing, "unchanged"

        existing.role = normalized_role
        existing.is_active = True
        if not existing.is_email_verified:
            existing.is_email_verified = True
            existing.email_verified_at = _utcnow()
        existing.token_version = int(existing.token_version or 0) + 1
        existing.updated_at = _utcnow()
        db.commit()
        db.refresh(existing)
        return existing, "promoted"

    cleaned_name = (full_name or "").strip()
    if not cleaned_name:
        raise ProvisioningError("STAFF_FULL_NAME is required when creating a new staff account.")
    valid_password = validate_staff_password(password)

    now = _utcnow()
    user = User(
        full_name=cleaned_name,
        email=normalized_email,
        password_hash=hash_password(valid_password),
        role=normalized_role,
        is_active=True,
        is_email_verified=True,
        email_verified_at=now,
        token_version=0,
        created_at=now,
        updated_at=now,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user, "created"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Provision or promote an IntelliDesk X staff account (agent or admin).",
    )
    parser.add_argument(
        "--promote-existing",
        action="store_true",
        help="Promote an existing account's role without modifying its password.",
    )
    args = parser.parse_args(argv)

    email = os.environ.get("STAFF_EMAIL")
    full_name = os.environ.get("STAFF_FULL_NAME")
    password = os.environ.get("STAFF_PASSWORD")
    role = os.environ.get("STAFF_ROLE", "agent")

    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    try:
        with session_factory() as db:
            user, action = provision_staff_user(
                db,
                email=email or "",
                role=role,
                full_name=full_name,
                password=password,
                promote_existing=args.promote_existing,
            )
        print(
            f"Staff account {action}: id={user.id} email={user.email} "
            f"role={user.role} active={user.is_active} verified={user.is_email_verified}"
        )
        return 0
    except ProvisioningError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
