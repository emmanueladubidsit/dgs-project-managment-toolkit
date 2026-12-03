"""design_documents: page specs with a frozen theme copy (ADR 0017, slice 2b)

Additive only: one new table with a nullable foreign key to design_systems (ON DELETE SET NULL,
so deleting a design system detaches its documents instead of removing them). Nothing existing
is changed. Downgrade drops the table (and the documents in it).

Revision ID: c6f8b0d2e157
Revises: b5e7a9c1d046
Create Date: 2026-12-03 23:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "c6f8b0d2e157"
down_revision: Union[str, Sequence[str], None] = "b5e7a9c1d046"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "design_documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("design_system_id", sa.Uuid(), nullable=True),
        sa.Column("theme_snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("snapshot_name", sa.String(length=120), nullable=True),
        sa.Column("spec", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["design_system_id"],
            ["design_systems.id"],
            name=op.f("fk_design_documents_design_system_id_design_systems"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_design_documents")),
    )


def downgrade() -> None:
    op.drop_table("design_documents")
