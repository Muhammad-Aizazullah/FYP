import uuid
from datetime import datetime
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, field_validator, model_validator

StreamType = Literal["rtsp", "rtsps", "mjpeg", "http", "https"]


def validate_stream_url(value: str) -> str:
    value = value.strip()
    parsed = urlsplit(value)

    if parsed.scheme.lower() not in {"rtsp", "rtsps", "http", "https"}:
        raise ValueError("Unsupported camera stream URL scheme.")

    if not parsed.hostname:
        raise ValueError("A valid camera host is required.")

    if parsed.fragment:
        raise ValueError("Camera stream URLs must not contain fragments.")

    try:
        if parsed.port is not None and not 1 <= parsed.port <= 65535:
            raise ValueError("Invalid camera stream port.")
    except ValueError as exc:
        raise ValueError("Invalid camera stream port.") from exc

    return value


class CameraDeleteRequest(BaseModel):
    preserve_recordings: bool = True


class CameraCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    location: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    stream_type: StreamType
    stream_url: str = Field(min_length=8, max_length=2048)

    @field_validator("stream_url")
    @classmethod
    def check_stream_url(cls, value: str) -> str:
        return validate_stream_url(value)

    @model_validator(mode="after")
    def check_stream_type_matches_url(self):
        scheme = urlsplit(self.stream_url).scheme.lower()
        allowed_schemes = {
            "rtsp": {"rtsp"},
            "rtsps": {"rtsps"},
            "http": {"http"},
            "https": {"https"},
            "mjpeg": {"http", "https"},
        }
        if scheme not in allowed_schemes[self.stream_type]:
            raise ValueError("The stream URL scheme does not match the selected stream type.")
        return self


class CameraUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    location: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    stream_type: StreamType | None = None
    stream_url: str | None = Field(default=None, min_length=8, max_length=2048)
    is_active: bool | None = None

    @field_validator("stream_url")
    @classmethod
    def check_stream_url(cls, value: str | None) -> str | None:
        if value is None:
            return value
        return validate_stream_url(value)

    @model_validator(mode="after")
    def check_stream_type_matches_url(self):
        if self.stream_type is not None and self.stream_url is not None:
            scheme = urlsplit(self.stream_url).scheme.lower()
            allowed_schemes = {
                "rtsp": {"rtsp"},
                "rtsps": {"rtsps"},
                "http": {"http"},
                "https": {"https"},
                "mjpeg": {"http", "https"},
            }
            if scheme not in allowed_schemes[self.stream_type]:
                raise ValueError("The stream URL scheme does not match the selected stream type.")
        return self


class CameraResponse(BaseModel):
    id: uuid.UUID
    name: str
    location: str | None
    description: str | None
    stream_type: str
    is_active: bool
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CameraPermissionUpdateRequest(BaseModel):
    operator_ids: list[uuid.UUID] = Field(max_length=100)

    @field_validator("operator_ids")
    @classmethod
    def check_unique_ids(cls, value: list[uuid.UUID]) -> list[uuid.UUID]:
        if len(value) != len(set(value)):
            raise ValueError("Duplicate operator IDs are not allowed.")
        return value


class CameraPermissionResponse(BaseModel):
    camera_id: uuid.UUID
    operator_ids: list[uuid.UUID]
