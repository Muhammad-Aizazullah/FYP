import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Uuid,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class VideoFrameEmbedding(Base):
    __tablename__ = "video_frame_embeddings"

    __table_args__ = (
        UniqueConstraint(
            "recording_id",
            "frame_timestamp_seconds",
            name="uq_video_frame_recording_timestamp",
        ),
        Index("ix_video_frame_camera_id", "camera_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    recording_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("recordings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    camera_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("cameras.id", ondelete="SET NULL"),
        nullable=True,
    )
    camera_name_snapshot: Mapped[str] = mapped_column(String(150), nullable=False)
    frame_timestamp_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    frame_relative_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    embedding: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    embedding_dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
