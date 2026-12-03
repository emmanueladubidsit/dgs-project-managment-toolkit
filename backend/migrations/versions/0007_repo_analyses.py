"""repo_analyses table (GitHub repository analyzer, ADR 0013)

Revision ID: 7a1c3e5b9d02
Revises: d2856bc6441f
Create Date: 2026-12-03 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '7a1c3e5b9d02'
down_revision: Union[str, Sequence[str], None] = 'd2856bc6441f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('repo_analyses',
    sa.Column('url', sa.String(length=300), nullable=False),
    sa.Column('owner', sa.String(length=100), nullable=False),
    sa.Column('repo', sa.String(length=100), nullable=False),
    sa.Column('commit_sha', sa.String(length=64), nullable=True),
    sa.Column('status', sa.String(length=20), nullable=False),
    sa.Column('error', sa.Text(), nullable=True),
    sa.Column('facts', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('sections', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('integration_hints', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('prompt_pack', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_repo_analyses'))
    )
    op.create_index(op.f('ix_repo_analyses_owner'), 'repo_analyses', ['owner'], unique=False)
    op.create_index(op.f('ix_repo_analyses_status'), 'repo_analyses', ['status'], unique=False)
    op.create_index(op.f('ix_repo_analyses_created_at'), 'repo_analyses', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_repo_analyses_created_at'), table_name='repo_analyses')
    op.drop_index(op.f('ix_repo_analyses_status'), table_name='repo_analyses')
    op.drop_index(op.f('ix_repo_analyses_owner'), table_name='repo_analyses')
    op.drop_table('repo_analyses')
