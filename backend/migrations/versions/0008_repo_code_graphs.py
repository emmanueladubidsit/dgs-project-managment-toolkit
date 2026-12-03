"""repo_code_graphs and repo_explorer_progress tables (repository code map, ADR 0014)

Additive only: two new tables, no change to existing tables or data.

Revision ID: 8b2d4f6a0e13
Revises: 7a1c3e5b9d02
Create Date: 2026-12-03 14:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8b2d4f6a0e13"
down_revision: Union[str, Sequence[str], None] = "7a1c3e5b9d02"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSONB = postgresql.JSONB(astext_type=sa.Text())


def upgrade() -> None:
    op.create_table(
        "repo_code_graphs",
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("graph", JSONB, nullable=False),
        sa.Column("stats", JSONB, nullable=False),
        sa.Column("truncated", JSONB, nullable=False),
        sa.Column("quests", JSONB, nullable=False),
        sa.Column("quiz", JSONB, nullable=False),
        sa.Column("ai", JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["repo_analyses.id"],
            name=op.f("fk_repo_code_graphs_analysis_id_repo_analyses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_repo_code_graphs")),
        sa.UniqueConstraint("analysis_id", name=op.f("uq_repo_code_graphs_analysis_id")),
    )
    op.create_table(
        "repo_explorer_progress",
        sa.Column("analysis_id", sa.Uuid(), nullable=False),
        sa.Column("visited", JSONB, nullable=False),
        sa.Column("quest_steps", JSONB, nullable=False),
        sa.Column("quiz_results", JSONB, nullable=False),
        sa.Column("xp", sa.Integer(), nullable=False),
        sa.Column("level", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["analysis_id"],
            ["repo_analyses.id"],
            name=op.f("fk_repo_explorer_progress_analysis_id_repo_analyses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_repo_explorer_progress")),
        sa.UniqueConstraint("analysis_id", name=op.f("uq_repo_explorer_progress_analysis_id")),
    )


def downgrade() -> None:
    op.drop_table("repo_explorer_progress")
    op.drop_table("repo_code_graphs")
