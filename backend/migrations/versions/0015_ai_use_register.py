"""ai_uses and ai_use_decisions: the AI use register (ADR 0022, slice 2)

Additive only: two new tables. `ai_uses` holds one AI use with its ten scores (JSON), tier, autonomy,
guardrails and override controls; links to a project or repository analysis are optional and set to NULL
if that row is deleted. `ai_use_decisions` is an append-only history (cascade-deleted with its AI use).
No existing table or row changes. Downgrade drops both tables and the data in them.

Revision ID: f1c3e5a7b924
Revises: e8b0d2f4a379
Create Date: 2026-12-08 12:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "f1c3e5a7b924"
down_revision: Union[str, Sequence[str], None] = "e8b0d2f4a379"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ai_uses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("kind", sa.String(length=30), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("repo_analysis_id", sa.Uuid(), nullable=True),
        sa.Column("capability_class", sa.String(length=20), nullable=True),
        sa.Column("autonomy_level", sa.Integer(), nullable=True),
        sa.Column("scores", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("criticality_total", sa.Integer(), nullable=True),
        sa.Column("tier", sa.String(length=15), nullable=False),
        sa.Column("guardrails", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("override_controls", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "kind IN ('workspace_feature', 'agent_on_project', 'external_tool', 'other')",
            name=op.f("ck_ai_uses_kind"),
        ),
        sa.CheckConstraint(
            "capability_class IS NULL OR capability_class IN ('generative', 'agentic', 'declarative')",
            name=op.f("ck_ai_uses_capability_class"),
        ),
        sa.CheckConstraint(
            "autonomy_level IS NULL OR autonomy_level BETWEEN 1 AND 6",
            name=op.f("ck_ai_uses_autonomy_level"),
        ),
        sa.CheckConstraint("status IN ('draft', 'assessed')", name=op.f("ck_ai_uses_status")),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name=op.f("fk_ai_uses_project_id_projects"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["repo_analysis_id"],
            ["repo_analyses.id"],
            name=op.f("fk_ai_uses_repo_analysis_id_repo_analyses"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_uses")),
    )
    op.create_index(op.f("ix_ai_uses_project_id"), "ai_uses", ["project_id"], unique=False)
    op.create_table(
        "ai_use_decisions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("ai_use_id", sa.Uuid(), nullable=False),
        sa.Column("outcome", sa.String(length=30), nullable=False),
        sa.Column("conditions", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("decided_by", sa.String(length=100), nullable=False),
        sa.Column("decided_on", sa.Date(), nullable=False),
        sa.Column("review_by", sa.Date(), nullable=True),
        sa.Column("snapshot", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "outcome IN ('approve', 'approve_with_conditions', 'pilot', 'restrict', 'extend', 'stop')",
            name=op.f("ck_ai_use_decisions_outcome"),
        ),
        sa.ForeignKeyConstraint(
            ["ai_use_id"],
            ["ai_uses.id"],
            name=op.f("fk_ai_use_decisions_ai_use_id_ai_uses"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_use_decisions")),
    )
    op.create_index(op.f("ix_ai_use_decisions_ai_use_id"), "ai_use_decisions", ["ai_use_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_ai_use_decisions_ai_use_id"), table_name="ai_use_decisions")
    op.drop_table("ai_use_decisions")
    op.drop_index(op.f("ix_ai_uses_project_id"), table_name="ai_uses")
    op.drop_table("ai_uses")
