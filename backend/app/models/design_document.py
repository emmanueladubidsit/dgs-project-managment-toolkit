"""Design documents (ADR 0017, slice 2b): a page spec plus a frozen copy of the theme it last
used, so deleting the design system never breaks or removes a document ("detached")."""

import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IdMixin, TimestampMixin


class DesignDocument(IdMixin, TimestampMixin, Base):
    __tablename__ = "design_documents"

    name: Mapped[str] = mapped_column(String(120))
    design_system_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("design_systems.id", ondelete="SET NULL"), nullable=True
    )
    theme_snapshot: Mapped[dict] = mapped_column(JSONB, default=dict)
    # Name of the design system the snapshot came from; set only when one was attached, so a
    # document with no design system id and a snapshot name is "detached".
    snapshot_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    spec: Mapped[dict] = mapped_column(JSONB, default=dict)
