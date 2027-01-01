from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _normalize_email(value: object) -> object:
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _validate_non_blank_password(value: str) -> str:
    if not value.strip():
        raise ValueError("password cannot be empty or whitespace.")
    return value


class UserRegister(BaseModel):
    """Request schema for public user registration (always creates a customer)."""

    full_name: str = Field(..., min_length=1, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("full_name", mode="before")
    @classmethod
    def validate_full_name(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("full_name cannot be empty or whitespace.")
        return cleaned

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return _normalize_email(value)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_non_blank_password(value)


class UserLogin(BaseModel):
    """Request schema for user login."""

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return _normalize_email(value)


class UserResponse(BaseModel):
    """Public user representation (never exposes password_hash)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    role: str
    is_active: bool
    is_email_verified: bool = False
    email_verified_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class RegisterResponse(UserResponse):
    """Registration response extending UserResponse with verification state."""

    requires_email_verification: bool
    message: str
    resend_cooldown_seconds: int | None = None


class TokenResponse(BaseModel):
    """JWT access token response returned after successful login."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserResponse


class VerifyEmailRequest(BaseModel):
    """Request schema for verifying an account email with a 6-digit OTP."""

    email: EmailStr
    otp_code: str = Field(..., min_length=6, max_length=6)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return _normalize_email(value)

    @field_validator("otp_code", mode="before")
    @classmethod
    def validate_otp_code(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if len(cleaned) != 6 or not cleaned.isascii() or not cleaned.isdigit():
            raise ValueError("otp_code must be exactly 6 digits.")
        return cleaned


class VerifyEmailResponse(BaseModel):
    """Response returned after successful email OTP verification."""

    message: str
    email: EmailStr
    is_email_verified: bool
    email_verified_at: datetime


class ResendVerificationOTPRequest(BaseModel):
    """Request schema for resending a 6-digit email verification OTP."""

    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return _normalize_email(value)


class ResendVerificationOTPResponse(BaseModel):
    """Response returned after requesting a replacement verification OTP."""

    message: str
    resend_cooldown_seconds: int


class ForgotPasswordRequest(BaseModel):
    """Request schema for initiating a password reset link email."""

    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        return _normalize_email(value)


class ForgotPasswordResponse(BaseModel):
    """Generic response preventing email enumeration on password reset requests."""

    message: str


class ResetPasswordRequest(BaseModel):
    """Request schema for completing a password reset using a single-use token."""

    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("token", mode="before")
    @classmethod
    def strip_token(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("token cannot be empty or whitespace.")
        return cleaned

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return _validate_non_blank_password(value)


class ResetPasswordResponse(BaseModel):
    """Response returned after successfully resetting a password."""

    message: str


class LogoutResponse(BaseModel):
    """Response returned after server-side session revocation."""

    message: str


class ChangePasswordRequest(BaseModel):
    """Request schema for an authenticated user changing their password."""

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return _validate_non_blank_password(value)


class ChangePasswordResponse(BaseModel):
    """Response returned after successfully changing a password."""

    message: str
