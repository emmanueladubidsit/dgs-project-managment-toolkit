"""Design systems (ADR 0017, slice 2a): the pasted Markdown, kept verbatim, plus the theme and
report parsed from it. Untrusted text: the theme only ever holds allow-listed values."""

from sqlalchemy import String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IdMixin, TimestampMixin


class DesignSystem(IdMixin, TimestampMixin, Base):
    __tablename__ = "design_systems"

    name: Mapped[str] = mapped_column(String(120))
    source_markdown: Mapped[str] = mapped_column(Text)
    theme: Mapped[dict] = mapped_column(JSONB, default=dict)
    report: Mapped[dict] = mapped_column(JSONB, default=dict)
