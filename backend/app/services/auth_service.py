from collections import deque
from datetime import datetime, timedelta, timezone
import hashlib
import math
import secrets
from threading import Lock
import time
from typing import Any
from urllib.parse import quote

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.email_verification_otp import EmailVerificationOTP
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.schemas.auth import UserRegister
from app.services import email_service

_password_hasher = PasswordHash((Argon2Hasher(),))


class AuthConfigError(RuntimeError):
    """Raised when required JWT configuration (e.g., JWT_SECRET_KEY) is missing."""


class DuplicateEmailError(Exception):
    """Raised when attempting to register with an email that already exists."""


class InvalidTokenError(Exception):
    """Raised when a JWT access token is malformed or fails verification."""


class TokenExpiredError(InvalidTokenError):
    """Raised when a JWT access token has expired."""


class EmailAlreadyVerifiedError(Exception):
    """Raised when verification or resend is requested for an already verified account."""


class InvalidOTPError(Exception):
    """Raised when an email verification OTP is missing or does not match."""


class OTPExpiredError(Exception):
    """Raised when an email verification OTP has expired."""


class OTPMaxAttemptsError(Exception):
    """Raised when an email verification OTP has exhausted its allowed attempts."""


class OTPCooldownError(Exception):
    """Raised when a replacement OTP is requested before the resend cooldown expires."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"Please wait {retry_after_seconds} seconds before requesting a new code."
        )


class InvalidResetTokenError(Exception):
    """Raised when a password reset token is unknown, consumed, or otherwise invalid."""


class ResetTokenExpiredError(Exception):
    """Raised when a password reset token has expired."""


class InvalidCurrentPasswordError(Exception):
    """Raised when the supplied current password does not match the stored hash."""


class RateLimitExceededError(Exception):
    """Raised when a request exceeds the configured per-client rate limit."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"Too many requests. Please wait {retry_after_seconds} seconds and try again."
        )


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-key sliding-window rate limiter.

    Suitable for single-process development/testing; pair with a shared store
    (e.g., Redis) or edge gateway limiter in multi-worker production deployments.
    """

    def __init__(self, *, max_requests: int = 5, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._lock = Lock()
        self._hits: dict[str, deque[float]] = {}

    def check_and_record(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._hits.setdefault(key, deque())
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                retry_after = max(1, math.ceil(self.window_seconds - (now - bucket[0])))
                raise RateLimitExceededError(retry_after_seconds=retry_after)
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


forgot_password_rate_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=60)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _require_jwt_secret() -> str:
    secret = get_settings().jwt_secret_key
    if not secret or not secret.strip():
        raise AuthConfigError(
            "JWT_SECRET_KEY environment variable must be configured."
        )
    return secret


def hash_password(password: str) -> str:
    """Hash a plaintext password or secret code using Argon2."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password or secret code against a stored Argon2 hash."""
    if not password_hash:
        return False
    try:
        return _password_hasher.verify(plain_password, password_hash)
    except (UnknownHashError, ValueError, TypeError):
        return False


def generate_email_otp() -> str:
    """Generate a cryptographically secure 6-digit numeric OTP string."""
    return f"{secrets.randbelow(1_000_000):06d}"


def generate_password_reset_token() -> str:
    """Generate a cryptographically secure URL-safe password reset token."""
    return secrets.token_urlsafe(32)


def hash_password_reset_token(raw_token: str) -> str:
    """Compute the SHA-256 hex digest of a raw password reset token."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def build_password_reset_url(raw_token: str) -> str:
    """Build the frontend password reset URL using FRONTEND_BASE_URL."""
    base_url = get_settings().frontend_base_url.strip().rstrip("/")
    encoded_token = quote(raw_token, safe="")
    return f"{base_url}/reset-password?token={encoded_token}"


def get_user_by_email(db: Session, email: str) -> User | None:
    """Look up a user by normalized email address."""
    normalized_email = email.strip().lower()
    statement = select(User).where(User.email == normalized_email)
    return db.scalars(statement).one_or_none()


def _get_user_by_email_for_update(db: Session, email: str) -> User | None:
    """Look up a user by normalized email with a row lock (FOR UPDATE on PostgreSQL)."""
    normalized_email = email.strip().lower()
    statement = (
        select(User)
        .where(User.email == normalized_email)
        .with_for_update()
    )
    return db.scalars(statement).one_or_none()


def _invalidate_active_otps(db: Session, user_id: int, now: datetime) -> None:
    db.execute(
        update(EmailVerificationOTP)
        .where(
            EmailVerificationOTP.user_id == user_id,
            EmailVerificationOTP.consumed_at.is_(None),
            EmailVerificationOTP.invalidated_at.is_(None),
        )
        .values(invalidated_at=now, updated_at=now)
    )


def _create_otp_challenge(
    db: Session,
    *,
    user: User,
    now: datetime,
    expire_minutes: int,
    max_attempts: int,
) -> tuple[EmailVerificationOTP, str]:
    otp_code = generate_email_otp()
    challenge = EmailVerificationOTP(
        user_id=user.id,
        otp_hash=hash_password(otp_code),
        expires_at=now + timedelta(minutes=expire_minutes),
        attempts=0,
        max_attempts=max_attempts,
        last_sent_at=now,
    )
    db.add(challenge)
    return challenge, otp_code


def register_user(db: Session, payload: UserRegister) -> tuple[User, bool, int | None]:
    """Register a new customer account.

    Returns (user, requires_email_verification, resend_cooldown_seconds).
    When EMAIL_VERIFICATION_ENABLED is false, the account is immediately marked verified.
    When true, a hashed 6-digit OTP is persisted and emailed via Resend atomically
    (rolling back user creation if delivery fails).
    """
    settings = get_settings()
    verification_enabled = settings.email_verification_enabled
    normalized_email = str(payload.email).strip().lower()

    if get_user_by_email(db, normalized_email) is not None:
        raise DuplicateEmailError("An account with this email already exists.")

    now = _utcnow()
    user = User(
        full_name=payload.full_name,
        email=normalized_email,
        password_hash=hash_password(payload.password),
        # Public registration always assigns the least-privileged role.
        role="customer",
        is_active=True,
        is_email_verified=not verification_enabled,
        email_verified_at=None if verification_enabled else now,
    )
    db.add(user)

    try:
        if not verification_enabled:
            db.commit()
            db.refresh(user)
            return user, False, None

        # Flush first so uniqueness constraints fail before attempting email delivery.
        db.flush()
        expire_minutes = settings.email_otp_expire_minutes
        max_attempts = settings.email_otp_max_attempts
        cooldown_seconds = settings.email_otp_resend_cooldown_seconds

        _, otp_code = _create_otp_challenge(
            db,
            user=user,
            now=now,
            expire_minutes=expire_minutes,
            max_attempts=max_attempts,
        )
        db.flush()

        email_service.send_verification_otp_email(
            to_email=user.email,
            full_name=user.full_name,
            otp_code=otp_code,
            expire_minutes=expire_minutes,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise DuplicateEmailError("An account with this email already exists.") from None
    except (email_service.EmailConfigurationError, email_service.EmailDeliveryError):
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise

    db.refresh(user)
    return user, True, cooldown_seconds


def verify_email_otp(db: Session, *, email: str, otp_code: str) -> User:
    """Validate a 6-digit OTP and mark the user's email address as verified.

    Locks the user row and active OTP record on PostgreSQL to prevent concurrent
    attempt-limit bypasses and double-consumption races.
    """
    now = _utcnow()
    user = _get_user_by_email_for_update(db, email)
    if user is None:
        raise InvalidOTPError("Invalid or expired verification code.")

    if user.is_email_verified:
        raise EmailAlreadyVerifiedError("Email address is already verified.")

    statement = (
        select(EmailVerificationOTP)
        .where(
            EmailVerificationOTP.user_id == user.id,
            EmailVerificationOTP.consumed_at.is_(None),
            EmailVerificationOTP.invalidated_at.is_(None),
        )
        .order_by(EmailVerificationOTP.id.desc())
        .limit(1)
        .with_for_update()
    )
    challenge = db.scalars(statement).one_or_none()
    if challenge is None:
        raise InvalidOTPError("Invalid or expired verification code.")

    if _as_utc(challenge.expires_at) <= now:
        challenge.invalidated_at = now
        challenge.updated_at = now
        db.commit()
        raise OTPExpiredError("Verification code has expired. Please request a new code.")

    if challenge.attempts >= challenge.max_attempts:
        challenge.invalidated_at = now
        challenge.updated_at = now
        db.commit()
        raise OTPMaxAttemptsError(
            "Maximum verification attempts exceeded. Please request a new code."
        )

    challenge.attempts += 1
    challenge.updated_at = now

    if not verify_password(otp_code, challenge.otp_hash):
        if challenge.attempts >= challenge.max_attempts:
            challenge.invalidated_at = now
            db.commit()
            raise OTPMaxAttemptsError(
                "Maximum verification attempts exceeded. Please request a new code."
            )
        remaining = challenge.max_attempts - challenge.attempts
        db.commit()
        raise InvalidOTPError(
            f"Invalid verification code. {remaining} attempt(s) remaining."
        )

    challenge.consumed_at = now
    _invalidate_active_otps(db, user.id, now)
    user.is_email_verified = True
    user.email_verified_at = now
    user.updated_at = now

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise

    db.refresh(user)
    return user


def resend_verification_otp(db: Session, *, email: str) -> int:
    """Issue and email a replacement 6-digit OTP, enforcing the resend cooldown.

    Returns the configured cooldown duration in seconds.
    Silently succeeds for unknown emails to prevent account enumeration.
    """
    settings = get_settings()
    cooldown_seconds = settings.email_otp_resend_cooldown_seconds
    expire_minutes = settings.email_otp_expire_minutes
    max_attempts = settings.email_otp_max_attempts
    now = _utcnow()

    user = _get_user_by_email_for_update(db, email)
    if user is None:
        return cooldown_seconds

    if user.is_email_verified:
        raise EmailAlreadyVerifiedError("Email address is already verified.")

    latest_stmt = (
        select(EmailVerificationOTP)
        .where(EmailVerificationOTP.user_id == user.id)
        .order_by(EmailVerificationOTP.last_sent_at.desc(), EmailVerificationOTP.id.desc())
        .limit(1)
        .with_for_update()
    )
    latest = db.scalars(latest_stmt).one_or_none()
    if latest is not None:
        elapsed = (now - _as_utc(latest.last_sent_at)).total_seconds()
        if elapsed < cooldown_seconds:
            retry_after = max(1, math.ceil(cooldown_seconds - elapsed))
            raise OTPCooldownError(retry_after_seconds=retry_after)

    try:
        _invalidate_active_otps(db, user.id, now)
        _, otp_code = _create_otp_challenge(
            db,
            user=user,
            now=now,
            expire_minutes=expire_minutes,
            max_attempts=max_attempts,
        )
        db.flush()

        email_service.send_verification_otp_email(
            to_email=user.email,
            full_name=user.full_name,
            otp_code=otp_code,
            expire_minutes=expire_minutes,
        )
        db.commit()
    except (email_service.EmailConfigurationError, email_service.EmailDeliveryError):
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise

    return cooldown_seconds


def _invalidate_outstanding_reset_tokens(
    db: Session,
    user_id: int,
    now: datetime,
) -> None:
    db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )


def request_password_reset(db: Session, *, email: str) -> None:
    """Generate and email a single-use password reset link for an eligible account.

    Silently returns for unknown emails, inactive accounts, or accounts still inside
    the per-user cooldown window to prevent email enumeration and inbox flooding.
    Rolls back token changes if email delivery fails.
    """
    settings = get_settings()
    expire_minutes = settings.password_reset_expire_minutes
    cooldown_seconds = settings.password_reset_cooldown_seconds
    now = _utcnow()

    user = _get_user_by_email_for_update(db, email)
    if user is None or not user.is_active:
        return

    latest_stmt = (
        select(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id)
        .order_by(PasswordResetToken.created_at.desc(), PasswordResetToken.id.desc())
        .limit(1)
        .with_for_update()
    )
    latest = db.scalars(latest_stmt).one_or_none()
    if latest is not None:
        elapsed = (now - _as_utc(latest.created_at)).total_seconds()
        if elapsed < cooldown_seconds:
            return

    raw_token = generate_password_reset_token()
    token_hash = hash_password_reset_token(raw_token)
    reset_url = build_password_reset_url(raw_token)

    try:
        _invalidate_outstanding_reset_tokens(db, user.id, now)
        reset_record = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=now + timedelta(minutes=expire_minutes),
            created_at=now,
        )
        db.add(reset_record)
        db.flush()

        email_service.send_password_reset_email(
            to_email=user.email,
            full_name=user.full_name,
            reset_url=reset_url,
            expire_minutes=expire_minutes,
        )
        db.commit()
    except (email_service.EmailConfigurationError, email_service.EmailDeliveryError):
        db.rollback()
        raise
    except SQLAlchemyError:
        db.rollback()
        raise


def reset_password(db: Session, *, raw_token: str, new_password: str) -> None:
    """Validate a single-use reset token, update the user's password, and invalidate tokens.

    Follows the global lock ordering (users -> password_reset_tokens) to avoid
    AB-BA deadlocks with concurrent reset requests on PostgreSQL.
    """
    token_hash = hash_password_reset_token(raw_token)
    now = _utcnow()

    # Non-locking lookup to discover user_id so we lock User before PasswordResetToken.
    owner_id = db.scalars(
        select(PasswordResetToken.user_id).where(
            PasswordResetToken.token_hash == token_hash
        )
    ).one_or_none()
    if owner_id is None:
        raise InvalidResetTokenError("Invalid or expired password reset token.")

    user = db.scalars(
        select(User).where(User.id == owner_id).with_for_update()
    ).one_or_none()
    reset_record = db.scalars(
        select(PasswordResetToken)
        .where(PasswordResetToken.token_hash == token_hash)
        .with_for_update()
    ).one_or_none()

    if reset_record is None or reset_record.consumed_at is not None:
        raise InvalidResetTokenError("Invalid or expired password reset token.")

    if _as_utc(reset_record.expires_at) <= now:
        reset_record.consumed_at = now
        db.commit()
        raise ResetTokenExpiredError(
            "Password reset token has expired. Please request a new reset link."
        )

    if user is None or not user.is_active:
        reset_record.consumed_at = now
        db.commit()
        raise InvalidResetTokenError("Invalid or expired password reset token.")

    user.password_hash = hash_password(new_password)
    user.token_version = int(user.token_version or 0) + 1
    user.updated_at = now
    reset_record.consumed_at = now
    _invalidate_outstanding_reset_tokens(db, user.id, now)

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise


def revoke_user_tokens(db: Session, *, user_id: int) -> None:
    """Increment token_version so all previously issued JWTs for this user are revoked."""
    now = _utcnow()
    user = db.scalars(
        select(User).where(User.id == user_id).with_for_update()
    ).one_or_none()
    if user is None:
        return

    user.token_version = int(user.token_version or 0) + 1
    user.updated_at = now
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise


def change_password(
    db: Session,
    *,
    user_id: int,
    current_password: str,
    new_password: str,
) -> None:
    """Verify current password, hash and save new password, and revoke existing JWTs."""
    now = _utcnow()
    user = db.scalars(
        select(User).where(User.id == user_id).with_for_update()
    ).one_or_none()
    if user is None or not user.password_hash:
        raise InvalidCurrentPasswordError("Current password is incorrect.")

    if not verify_password(current_password, user.password_hash):
        raise InvalidCurrentPasswordError("Current password is incorrect.")

    user.password_hash = hash_password(new_password)
    user.token_version = int(user.token_version or 0) + 1
    user.updated_at = now
    _invalidate_outstanding_reset_tokens(db, user.id, now)

    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise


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
    now = _utcnow()
    expire = now + delta

    claims: dict[str, Any] = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role,
        "tv": int(user.token_version or 0),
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
            options={"require": ["sub", "exp", "tv"]},
        )
    except jwt.ExpiredSignatureError:
        raise TokenExpiredError("Access token has expired.") from None
    except jwt.InvalidTokenError:
        raise InvalidTokenError("Invalid access token.") from None

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdigit():
        raise InvalidTokenError("Invalid access token subject.")

    token_version = payload.get("tv")
    if (
        isinstance(token_version, bool)
        or not isinstance(token_version, int)
        or token_version < 0
    ):
        raise InvalidTokenError("Invalid access token version.")

    return payload
