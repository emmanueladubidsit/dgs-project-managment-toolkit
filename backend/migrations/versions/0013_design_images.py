"""design_images: uploaded pictures for design documents (ADR 0017, slice 2c)

Additive only: one new table with a nullable foreign key to design_documents (ON DELETE CASCADE, so
deleting a document removes its pictures). Nothing existing is changed. Downgrade drops the table
(and the pictures in it).

Revision ID: d7a9c1e3f268
Revises: c6f8b0d2e157
Create Date: 2026-12-05 09:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "d7a9c1e3f268"
down_revision: Union[str, Sequence[str], None] = "c6f8b0d2e157"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "design_images",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("mime", sa.String(length=20), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("bytes", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "mime IN ('image/png', 'image/jpeg')", name=op.f("ck_design_images_mime")
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["design_documents.id"],
            name=op.f("fk_design_images_document_id_design_documents"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_design_images")),
    )
    op.create_index(
        op.f("ix_design_images_document_id"), "design_images", ["document_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_design_images_document_id"), table_name="design_images")
    op.drop_table("design_images")
