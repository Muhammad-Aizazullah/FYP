import sqlalchemy as sa

from alembic import op

revision = "d91a7c4e2b60"
down_revision = "c82f1a7e9b31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "recordings",
        sa.Column("camera_location_snapshot", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "recordings",
        sa.Column("camera_description_snapshot", sa.String(length=2000), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("recordings", "camera_description_snapshot")
    op.drop_column("recordings", "camera_location_snapshot")
