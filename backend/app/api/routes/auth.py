import logging
import traceback

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import ip_rate_limit
from app.core.security import get_current_active_user
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    ChangePasswordResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LogoutResponse,
    RegisterResponse,
    ResendVerificationOTPRequest,
    ResendVerificationOTPResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
    VerifyEmailRequest,
    VerifyEmailResponse,
)
from app.schemas.user import UserProfileUpdateRequest
from app.services import auth_service, user_service
from app.services.auth_service import (
    AuthConfigError,
    DuplicateEmailError,
    EmailAlreadyVerifiedError,
    InvalidCurrentPasswordError,
    InvalidOTPError,
    InvalidResetTokenError,
    OTPCooldownError,
    OTPExpiredError,
    OTPMaxAttemptsError,
    ResetTokenExpiredError,
)
from app.services.email_service import EmailConfigurationError, EmailDeliveryError

router = APIRouter(prefix="/auth", tags=["Authentication"])
logger = logging.getLogger(__name__)

_limit_login = ip_rate_limit(
    "auth_login",
    "rate_limit_login_max_requests",
    "rate_limit_login_window_seconds",
)
_limit_register = ip_rate_limit(
    "auth_register",
    "rate_limit_register_max_requests",
    "rate_limit_register_window_seconds",
)
_limit_verify_email = ip_rate_limit(
    "auth_verify_email",
    "rate_limit_verify_email_max_requests",
    "rate_limit_verify_email_window_seconds",
)
_limit_resend_otp = ip_rate_limit(
    "auth_resend_otp",
    "rate_limit_resend_otp_max_requests",
    "rate_limit_resend_otp_window_seconds",
)
_limit_forgot_password = ip_rate_limit(
    "auth_forgot_password",
    "rate_limit_forgot_password_max_requests",
    "rate_limit_forgot_password_window_seconds",
)
_limit_reset_password = ip_rate_limit(
    "auth_reset_password",
    "rate_limit_reset_password_max_requests",
    "rate_limit_reset_password_window_seconds",
)

_DATABASE_ERROR_DETAIL = "A database error occurred while processing the request."
_EMAIL_UNAVAILABLE_DETAIL = (
    "Unable to send verification email right now. Please try again later."
)
_RESET_EMAIL_UNAVAILABLE_DETAIL = (
    "Unable to send password reset email right now. Please try again later."
)
_FORGOT_PASSWORD_GENERIC_MESSAGE = (
    "If an account exists for that email address, a password reset link has been sent."
)


def _log_database_error(operation: str, exc: SQLAlchemyError) -> None:
    """Log safe database failure diagnostics without exposing SQL parameters or secrets."""
    orig = getattr(exc, "orig", None)
    orig_type = type(orig).__name__ if orig is not None else "None"
    sqlstate = getattr(orig, "sqlstate", None)
    diag = getattr(orig, "diag", None)
    primary_msg = getattr(diag, "message_primary", None)
    tb = "".join(traceback.format_tb(exc.__traceback__))

    logger.error(
        "Database error during auth.%s: error_type=%s orig_type=%s sqlstate=%s message=%s\n%s",
        operation,
        type(exc).__name__,
        orig_type,
        sqlstate,
        primary_msg or "unavailable",
        tb,
    )


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: UserRegister,
    _rate_limit: None = Depends(_limit_register),
    db: Session = Depends(get_db),
) -> RegisterResponse:
    """Register a new customer account, sending an OTP when email verification is enabled."""
    try:
        user, requires_verification, cooldown_seconds = auth_service.register_user(
            db, payload
        )
    except DuplicateEmailError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    except (EmailConfigurationError, EmailDeliveryError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_EMAIL_UNAVAILABLE_DETAIL,
        ) from None
    except SQLAlchemyError as exc:
        _log_database_error("register", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    base = UserResponse.model_validate(user)
    message = (
        "Account created. Please check your email for the 6-digit verification code."
        if requires_verification
        else "Account created successfully."
    )
    return RegisterResponse(
        **base.model_dump(),
        requires_email_verification=requires_verification,
        message=message,
        resend_cooldown_seconds=cooldown_seconds,
    )


@router.post(
    "/verify-email",
    response_model=VerifyEmailResponse,
    status_code=status.HTTP_200_OK,
)
def verify_email(
    payload: VerifyEmailRequest,
    _rate_limit: None = Depends(_limit_verify_email),
    db: Session = Depends(get_db),
) -> VerifyEmailResponse:
    """Verify a user's email address using a 6-digit single-use OTP."""
    try:
        user = auth_service.verify_email_otp(
            db,
            email=str(payload.email),
            otp_code=payload.otp_code,
        )
    except EmailAlreadyVerifiedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    except (InvalidOTPError, OTPExpiredError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from None
    except OTPMaxAttemptsError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        ) from None
    except SQLAlchemyError as exc:
        _log_database_error("verify_email", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    return VerifyEmailResponse(
        message="Email address verified successfully.",
        email=user.email,
        is_email_verified=user.is_email_verified,
        email_verified_at=user.email_verified_at,
    )


@router.post(
    "/resend-verification-otp",
    response_model=ResendVerificationOTPResponse,
    status_code=status.HTTP_200_OK,
)
def resend_verification_otp(
    payload: ResendVerificationOTPRequest,
    response: Response,
    _rate_limit: None = Depends(_limit_resend_otp),
    db: Session = Depends(get_db),
) -> ResendVerificationOTPResponse:
    """Send a replacement 6-digit verification OTP subject to the resend cooldown."""
    try:
        cooldown_seconds = auth_service.resend_verification_otp(
            db,
            email=str(payload.email),
        )
    except EmailAlreadyVerifiedError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from None
    except OTPCooldownError as exc:
        response.headers["Retry-After"] = str(exc.retry_after_seconds)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from None
    except (EmailConfigurationError, EmailDeliveryError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_EMAIL_UNAVAILABLE_DETAIL,
        ) from None
    except SQLAlchemyError as exc:
        _log_database_error("resend_verification_otp", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    return ResendVerificationOTPResponse(
        message="If the account requires verification, a new 6-digit code has been sent.",
        resend_cooldown_seconds=cooldown_seconds,
    )


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    status_code=status.HTTP_200_OK,
)
def forgot_password(
    payload: ForgotPasswordRequest,
    _rate_limit: None = Depends(_limit_forgot_password),
    db: Session = Depends(get_db),
) -> ForgotPasswordResponse:
    """Request a single-use password reset link email without revealing account existence."""
    try:
        auth_service.request_password_reset(db, email=str(payload.email))
    except (EmailConfigurationError, EmailDeliveryError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_RESET_EMAIL_UNAVAILABLE_DETAIL,
        ) from None
    except SQLAlchemyError as exc:
        _log_database_error("forgot_password", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    return ForgotPasswordResponse(message=_FORGOT_PASSWORD_GENERIC_MESSAGE)


@router.post(
    "/reset-password",
    response_model=ResetPasswordResponse,
    status_code=status.HTTP_200_OK,
)
def reset_password(
    payload: ResetPasswordRequest,
    _rate_limit: None = Depends(_limit_reset_password),
    db: Session = Depends(get_db),
) -> ResetPasswordResponse:
    """Reset a user's password using a valid single-use reset token."""
    try:
        auth_service.reset_password(
            db,
            raw_token=payload.token,
            new_password=payload.new_password,
        )
    except (InvalidResetTokenError, ResetTokenExpiredError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from None
    except SQLAlchemyError as exc:
        _log_database_error("reset_password", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    return ResetPasswordResponse(
        message="Password has been reset successfully. You can now sign in with your new password."
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
)
def login(
    payload: UserLogin,
    _rate_limit: None = Depends(_limit_login),
    db: Session = Depends(get_db),
) -> TokenResponse | JSONResponse:
    """Authenticate a user and return a signed JWT access token."""
    try:
        user = auth_service.authenticate_user(db, str(payload.email), payload.password)
    except SQLAlchemyError as exc:
        _log_database_error("login", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account.",
        )

    if get_settings().email_verification_enabled and not user.is_email_verified:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={
                "detail": (
                    "Email address is not verified. Please verify your email "
                    "with the 6-digit code sent to your inbox."
                ),
                "code": "email_not_verified",
            },
            headers={"X-Auth-Error": "email_not_verified"},
        )

    try:
        access_token, expires_in = auth_service.create_access_token(user)
    except AuthConfigError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service is not configured.",
        ) from None

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=expires_in,
        user=UserResponse.model_validate(user),
    )


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def read_current_user(
    current_user: User = Depends(get_current_active_user),
) -> UserResponse:
    """Return the currently authenticated active user's profile."""
    return current_user


@router.patch(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
)
def update_current_user_profile(
    payload: UserProfileUpdateRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """Update safe self-service profile fields (full_name only)."""
    try:
        return user_service.update_own_profile(
            db,
            user_id=current_user.id,
            full_name=payload.full_name,
        )
    except SQLAlchemyError as exc:
        _log_database_error("update_profile", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None


@router.post(
    "/logout",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
)
def logout(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Revoke all existing JWT access tokens for the authenticated user."""
    try:
        auth_service.revoke_user_tokens(db, user_id=current_user.id)
    except SQLAlchemyError as exc:
        _log_database_error("logout", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    return LogoutResponse(
        message="Signed out successfully. Existing access tokens have been revoked."
    )


@router.post(
    "/change-password",
    response_model=ChangePasswordResponse,
    status_code=status.HTTP_200_OK,
)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> ChangePasswordResponse:
    """Change the authenticated user's password and revoke existing JWTs."""
    try:
        auth_service.change_password(
            db,
            user_id=current_user.id,
            current_password=payload.current_password,
            new_password=payload.new_password,
        )
    except InvalidCurrentPasswordError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from None
    except SQLAlchemyError as exc:
        _log_database_error("change_password", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=_DATABASE_ERROR_DETAIL,
        ) from None

    return ChangePasswordResponse(
        message="Password changed successfully. Please sign in again with your new password."
    )
