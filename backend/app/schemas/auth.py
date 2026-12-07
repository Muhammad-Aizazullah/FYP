import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.password_policy import validate_password


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=1)

    @field_validator("new_password")
    @classmethod
    def check_password_policy(cls, value: str) -> str:
        errors = validate_password(value)

        if errors:
            raise ValueError(" ".join(errors))

        return value


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    token: str = Field(min_length=32, max_length=128)
    new_password: str = Field(min_length=1)

    @field_validator("new_password")
    @classmethod
    def check_password_policy(cls, value: str) -> str:
        errors = validate_password(value)

        if errors:
            raise ValueError(" ".join(errors))

        return value


class UserResponse(BaseModel):
    id: uuid.UUID
    full_name: str
    email: EmailStr
    role: str

    model_config = {"from_attributes": True}


class CSRFResponse(BaseModel):
    csrf_token: str


class AuthMessage(BaseModel):
    message: str
