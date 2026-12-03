"""design_systems: pasted design-system Markdown, parsed theme and report (ADR 0017, slice 2a)

Additive only: one new table. Nothing existing is changed. Downgrade drops the table (and the
design systems stored in it).

Revision ID: b5e7a9c1d046
Revises: a4d6f8b2c035
Create Date: 2026-12-03 22:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "b5e7a9c1d046"
down_revision: Union[str, Sequence[str], None] = "a4d6f8b2c035"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "design_systems",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("source_markdown", sa.Text(), nullable=False),
        sa.Column("theme", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("report", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_design_systems")),
    )


def downgrade() -> None:
    op.drop_table("design_systems")
