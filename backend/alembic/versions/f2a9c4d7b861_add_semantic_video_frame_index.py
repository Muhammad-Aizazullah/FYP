"""add semantic video frame index"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f2a9c4d7b861"
down_revision: str | None = "e7a2c9d14b63"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "recordings",
        sa.Column(
            "index_status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
    )
    op.add_column(
        "recordings",
        sa.Column(
            "index_attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    op.add_column(
        "recordings",
        sa.Column("index_error", sa.Text(), nullable=True),
    )
    op.add_column(
        "recordings",
        sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "video_frame_embeddings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("recording_id", sa.Uuid(), nullable=False),
        sa.Column("camera_id", sa.Uuid(), nullable=True),
        sa.Column("camera_name_snapshot", sa.String(length=150), nullable=False),
        sa.Column("frame_timestamp_seconds", sa.Integer(), nullable=False),
        sa.Column("frame_relative_path", sa.String(length=1024), nullable=False),
        sa.Column("embedding", sa.LargeBinary(), nullable=False),
        sa.Column("embedding_dimension", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["recording_id"],
            ["recordings.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["camera_id"],
            ["cameras.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "recording_id",
            "frame_timestamp_seconds",
            name="uq_video_frame_recording_timestamp",
        ),
    )
    op.create_index(
        "ix_video_frame_embeddings_recording_id",
        "video_frame_embeddings",
        ["recording_id"],
    )
    op.create_index(
        "ix_video_frame_camera_id",
        "video_frame_embeddings",
        ["camera_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_video_frame_camera_id", table_name="video_frame_embeddings")
    op.drop_index(
        "ix_video_frame_embeddings_recording_id",
        table_name="video_frame_embeddings",
    )
    op.drop_table("video_frame_embeddings")
    op.drop_column("recordings", "indexed_at")
    op.drop_column("recordings", "index_error")
    op.drop_column("recordings", "index_attempts")
    op.drop_column("recordings", "index_status")
