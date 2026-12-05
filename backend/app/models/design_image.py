"""Images uploaded for design documents (ADR 0017, slice 2c). The stored bytes are always our
own re-encode (PNG or JPEG, metadata-free, long side at most 1,600 px); the upload is never kept."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, LargeBinary, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IdMixin


class DesignImage(IdMixin, Base):
    __tablename__ = "design_images"
    __table_args__ = (CheckConstraint("mime IN ('image/png', 'image/jpeg')", name="mime"),)

    # Null until a document that uses the image is saved; unreferenced images older than 24 hours
    # are purged (services/design_document/images.py).
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("design_documents.id", ondelete="CASCADE"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120))
    mime: Mapped[str] = mapped_column(String(20))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    sha256: Mapped[str] = mapped_column(String(64))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    size_bytes: Mapped[int] = mapped_column("bytes", Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
