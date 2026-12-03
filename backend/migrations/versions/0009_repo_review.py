"""repo_analyses: local source and review columns (ADR 0015)

Additive only: new columns with defaults. Existing rows become source_kind 'github',
review_status 'pending', an empty review and no AI consent. Nothing is dropped or rewritten.

Revision ID: 9c3e5a7b1f24
Revises: 8b2d4f6a0e13
Create Date: 2026-12-03 18:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "9c3e5a7b1f24"
down_revision: Union[str, Sequence[str], None] = "8b2d4f6a0e13"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "repo_analyses",
        sa.Column("source_kind", sa.String(length=10), server_default="github", nullable=False),
    )
    op.add_column("repo_analyses", sa.Column("source_label", sa.String(length=200), nullable=True))
    op.add_column("repo_analyses", sa.Column("local_path", sa.Text(), nullable=True))
    op.add_column(
        "repo_analyses",
        sa.Column("ai_consent", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "repo_analyses",
        sa.Column(
            "review",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "repo_analyses",
        sa.Column("review_status", sa.String(length=20), server_default="pending", nullable=False),
    )
    op.create_index(
        op.f("ix_repo_analyses_source_kind"), "repo_analyses", ["source_kind"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_repo_analyses_source_kind"), table_name="repo_analyses")
    for column in ("review_status", "review", "ai_consent", "local_path", "source_label",
                   "source_kind"):  # fmt: skip
        op.drop_column("repo_analyses", column)
