from pydantic import BaseModel, Field


class TextSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    limit: int = Field(default=20, ge=1, le=50)


class ImageSearchRequest(BaseModel):
    limit: int = Field(default=20, ge=1, le=50)
