"""repo_finding_waivers: waived review findings (ADR 0019 A)

Additive only: one new table keyed by repository identity (GitHub URL, or "local:" plus a SHA-256
of the folder path) and the stable finding key, so a waiver survives a re-review and deleting an
analysis. No existing table or row changes. Downgrade drops the table (and the waivers in it).

Revision ID: e8b0d2f4a379
Revises: d7a9c1e3f268
Create Date: 2026-12-05 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e8b0d2f4a379"
down_revision: Union[str, Sequence[str], None] = "d7a9c1e3f268"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "repo_finding_waivers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source_kind", sa.String(length=10), nullable=False),
        sa.Column("repo_identity", sa.String(length=300), nullable=False),
        sa.Column("finding_key", sa.String(length=40), nullable=False),
        sa.Column("rule_id", sa.String(length=100), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("owner", sa.String(length=100), nullable=False),
        sa.Column("waived_on", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "source_kind IN ('github', 'local')",
            name=op.f("ck_repo_finding_waivers_source_kind"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_repo_finding_waivers")),
        sa.UniqueConstraint(
            "source_kind",
            "repo_identity",
            "finding_key",
            name=op.f("uq_repo_finding_waivers_source_kind"),
        ),
    )
    op.create_index(
        op.f("ix_repo_finding_waivers_repo_identity"),
        "repo_finding_waivers",
        ["repo_identity"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_repo_finding_waivers_repo_identity"), table_name="repo_finding_waivers")
    op.drop_table("repo_finding_waivers")
