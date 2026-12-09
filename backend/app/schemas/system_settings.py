from pydantic import BaseModel, Field, model_validator


class StoragePolicyUpdate(BaseModel):
    maximum_gb: float = Field(gt=0, le=10240)
    reserve_gb: float = Field(ge=0, le=10239.999)
    retention_days: int = Field(ge=1, le=14)

    @model_validator(mode="after")
    def validate_reserve(self):
        if self.reserve_gb >= self.maximum_gb:
            raise ValueError("Reserved capacity must be lower than the storage limit.")
        return self
