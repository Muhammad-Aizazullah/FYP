import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.password_policy import validate_password


class InvitationCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    role: Literal["admin", "security_operator"]


class InvitationResponse(BaseModel):
    message: str
    invitation_url: str | None = None
    expires_at: datetime


class InvitationAcceptRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=1)

    @field_validator("password")
    @classmethod
    def check_password_policy(cls, value: str) -> str:
        errors = validate_password(value)

        if errors:
            raise ValueError(" ".join(errors))

        return value


class ManagedUserResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: EmailStr
    role: str
    is_active: bool
    is_verified: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserStatusUpdateRequest(BaseModel):
    is_active: bool
