import uuid

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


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
