"""design_analyses and design_finding_waivers: system design analysis (ADR 0023, slice 3)

Additive only: two new tables. `design_analyses` keeps each analysis report (paths, line numbers and rule
text; no file contents and no folder path) so the next run can be compared with it. `design_finding_waivers`
holds the owner's accepted findings, keyed by folder identity (a SHA-256, never a path) and the stable
finding key. No existing table or row changes. Downgrade drops both tables and the data in them.

Revision ID: a3c5e7f9b124
Revises: f1c3e5a7b924
Create Date: 2026-12-09 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "a3c5e7f9b124"
down_revision: Union[str, Sequence[str], None] = "f1c3e5a7b924"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "design_analyses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_kind", sa.String(length=10), nullable=False),
        sa.Column("source_label", sa.String(length=200), nullable=False),
        sa.Column("identity", sa.String(length=80), nullable=False),
        sa.Column("constraints", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("report", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "source_kind IN ('project', 'folder', 'analysis')",
            name=op.f("ck_design_analyses_source_kind"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_design_analyses")),
    )
    op.create_index(op.f("ix_design_analyses_identity"), "design_analyses", ["identity"], unique=False)
    op.create_table(
        "design_finding_waivers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("identity", sa.String(length=80), nullable=False),
        sa.Column("finding_key", sa.String(length=60), nullable=False),
        sa.Column("rule_id", sa.String(length=100), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("owner", sa.String(length=100), nullable=False),
        sa.Column("waived_on", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_design_finding_waivers")),
        sa.UniqueConstraint("identity", "finding_key", name=op.f("uq_design_finding_waivers_identity")),
    )
    op.create_index(op.f("ix_design_finding_waivers_identity"), "design_finding_waivers", ["identity"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_design_finding_waivers_identity"), table_name="design_finding_waivers")
    op.drop_table("design_finding_waivers")
    op.drop_index(op.f("ix_design_analyses_identity"), table_name="design_analyses")
    op.drop_table("design_analyses")
