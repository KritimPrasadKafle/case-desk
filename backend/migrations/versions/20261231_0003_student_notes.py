"""student notes

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-31
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Nullable with no default: old code that does not know the column keeps working
    # while old and new pods run side by side during the rollout.
    op.add_column("students", sa.Column("notes", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("students", "notes")
