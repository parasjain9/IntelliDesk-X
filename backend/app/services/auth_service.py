from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.user import User
from app.schemas.auth import UserRegister

_password_hasher = PasswordHash((Argon2Hasher(),))


class AuthConfigError(RuntimeError):
    """Raised when required JWT configuration (e.g., JWT_SECRET_KEY) is missing."""


class DuplicateEmailError(Exception):
    """Raised when attempting to register with an email that already exists."""


class InvalidTokenError(Exception):
    """Raised when a JWT access token is malformed or fails verification."""


class TokenExpiredError(InvalidTokenError):
    """Raised when a JWT access token has expired."""


def _require_jwt_secret() -> str:
    secret = get_settings().jwt_secret_key
    if not secret or not secret.strip():
        raise AuthConfigError(
            "JWT_SECRET_KEY environment variable must be configured."
        )
    return secret


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash."""
    if not password_hash:
        return False
    try:
        return _password_hasher.verify(plain_password, password_hash)
    except (UnknownHashError, ValueError, TypeError):
        return False


def get_user_by_email(db: Session, email: str) -> User | None:
    """Look up a user by normalized email address."""
    normalized_email = email.strip().lower()
    statement = select(User).where(User.email == normalized_email)
    return db.scalars(statement).one_or_none()


def register_user(db: Session, payload: UserRegister) -> User:
    """Register a new customer account with an Argon2-hashed password."""
    normalized_email = str(payload.email).strip().lower()
    if get_user_by_email(db, normalized_email) is not None:
        raise DuplicateEmailError("An account with this email already exists.")

    user = User(
        full_name=payload.full_name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        # Public registration always assigns the least-privileged role.
        role="customer",
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DuplicateEmailError("An account with this email already exists.") from None
    except SQLAlchemyError:
        db.rollback()
        raise
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    """Authenticate a user by email and password, returning None on mismatch."""
    user = get_user_by_email(db, email)
    if user is None or not user.password_hash:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def create_access_token(
    user: User,
    *,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Create a signed JWT access token for a user.

    Returns (encoded_token, expires_in_seconds).
    """
    settings = get_settings()
    secret = _require_jwt_secret()

    delta = (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.jwt_access_token_expire_minutes)
    )
    now = datetime.now(timezone.utc)
    expire = now + delta

    claims: dict[str, Any] = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "iat": now,
        "exp": expire,
    }
    encoded = jwt.encode(claims, secret, algorithm=settings.jwt_algorithm)
    return encoded, max(0, int(delta.total_seconds()))


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token, returning its claims."""
    settings = get_settings()
    secret = _require_jwt_secret()

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp"]},
        )
    except jwt.ExpiredSignatureError:
        raise TokenExpiredError("Access token has expired.") from None
    except jwt.InvalidTokenError:
        raise InvalidTokenError("Invalid access token.") from None

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdigit():
        raise InvalidTokenError("Invalid access token subject.")

    return payload
