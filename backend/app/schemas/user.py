from typing import Literal

from pydantic import BaseModel, Field, field_validator

UserRoleLiteral = Literal["customer", "agent", "admin"]


class UserRoleUpdateRequest(BaseModel):
    """Admin request schema for updating a user's RBAC role."""

    role: UserRoleLiteral


class UserStatusUpdateRequest(BaseModel):
    """Admin request schema for activating or deactivating a user account."""

    is_active: bool


class UserProfileUpdateRequest(BaseModel):
    """Self-service profile update limited to safe non-privileged fields."""

    full_name: str = Field(..., min_length=1, max_length=150)

    @field_validator("full_name", mode="before")
    @classmethod
    def validate_full_name(cls, value: object) -> object:
        if value is None:
            raise ValueError("full_name cannot be null.")
        if not isinstance(value, str):
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("full_name cannot be empty or whitespace.")
        return cleaned
