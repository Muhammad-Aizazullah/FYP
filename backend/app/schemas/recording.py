import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RecordingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    camera_id: uuid.UUID | None
    camera_name_snapshot: str
    camera_location_snapshot: str | None
    camera_description_snapshot: str | None
    file_name: str
    status: str
    started_at: datetime
    ended_at: datetime | None
    duration_seconds: int
    file_size_bytes: int
    index_status: str
    indexed_at: datetime | None
    detection_status: str
    detected_at: datetime | None
    created_at: datetime


class RecordingListResponse(BaseModel):
    items: list[RecordingResponse]
    total: int
    limit: int
    offset: int


class RecordingStatusUpdateRequest(BaseModel):
    status: str = Field(min_length=1, max_length=20)
    ended_at: datetime | None = None
    duration_seconds: int = Field(default=0, ge=0)
    file_size_bytes: int = Field(default=0, ge=0)


class RecordingDeleteRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
