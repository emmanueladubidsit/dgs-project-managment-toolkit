"""repo_analyses: heartbeat_at (last status change of a running analysis)

Additive only: one nullable timestamp. Existing rows keep NULL and fall back to created_at when
the stale check runs. Nothing is dropped or rewritten.

Revision ID: a4d6f8b2c035
Revises: 9c3e5a7b1f24
Create Date: 2026-12-03 20:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a4d6f8b2c035"
down_revision: Union[str, Sequence[str], None] = "9c3e5a7b1f24"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "repo_analyses", sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("repo_analyses", "heartbeat_at")
