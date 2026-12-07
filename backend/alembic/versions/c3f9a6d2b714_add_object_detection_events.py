"""add tracked object detection events"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c3f9a6d2b714"
down_revision: str | None = "f2a9c4d7b861"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "recordings",
        sa.Column(
            "detection_status",
            sa.String(length=20),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
    )
    op.add_column(
        "recordings",
        sa.Column(
            "detection_attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),
    )
    op.add_column(
        "recordings",
        sa.Column("detection_error", sa.Text(), nullable=True),
    )
    op.add_column(
        "recordings",
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "detection_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("recording_id", sa.Uuid(), nullable=False),
        sa.Column("camera_id", sa.Uuid(), nullable=True),
        sa.Column("camera_name_snapshot", sa.String(length=150), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("timestamp_seconds", sa.Float(), nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("class_name", sa.String(length=100), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("track_id", sa.Integer(), nullable=True),
        sa.Column("bounding_box", sa.JSON(), nullable=False),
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
    )
    op.create_index(
        "ix_detection_event_camera_id",
        "detection_events",
        ["camera_id"],
    )
    op.create_index(
        "ix_detection_event_recording_id",
        "detection_events",
        ["recording_id"],
    )
    op.create_index(
        "ix_detection_event_class_name",
        "detection_events",
        ["class_name"],
    )
    op.create_index(
        "ix_detection_event_detected_at",
        "detection_events",
        ["detected_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_detection_event_detected_at",
        table_name="detection_events",
    )
    op.drop_index(
        "ix_detection_event_class_name",
        table_name="detection_events",
    )
    op.drop_index(
        "ix_detection_event_recording_id",
        table_name="detection_events",
    )
    op.drop_index(
        "ix_detection_event_camera_id",
        table_name="detection_events",
    )
    op.drop_table("detection_events")
    op.drop_column("recordings", "detected_at")
    op.drop_column("recordings", "detection_error")
    op.drop_column("recordings", "detection_attempts")
    op.drop_column("recordings", "detection_status")
