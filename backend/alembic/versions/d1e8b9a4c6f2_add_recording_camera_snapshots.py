"""add historical camera details to recordings"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d1e8b9a4c6f2"
down_revision: str | None = "c82f1a7e9b31"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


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
