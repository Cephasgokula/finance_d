from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import UserRole, UserStatus

__all__ = [
    "UserCreate",
    "UserStatusUpdate",
    "PasswordResetRequest",
    "UserResponse",
    "UserListResponse",
]


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        email = value.strip().lower()
        if "@" not in email:
            raise ValueError("Email must be valid.")
        return email


class PasswordResetRequest(BaseModel):
    temporary_password: str = Field(min_length=8, max_length=128)


class UserStatusUpdate(BaseModel):
    status: UserStatus


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: UserRole
    status: UserStatus
    must_change_password: bool
    created_at: datetime
    last_login: datetime | None = None


class UserListResponse(BaseModel):
    items: list[UserResponse]
    total: int
    page: int
    limit: int
    pages: int
    has_next: bool
    has_prev: bool
