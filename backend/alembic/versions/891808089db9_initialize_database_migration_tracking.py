"""initialize database migration tracking

Revision ID: 891808089db9
Revises:
Create Date: 2026-12-06 06:12:32.737478

"""

from collections.abc import Sequence

revision: str = "891808089db9"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
