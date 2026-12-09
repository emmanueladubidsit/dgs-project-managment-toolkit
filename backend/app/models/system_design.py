# ruff: noqa: E501
"""System design analyses (ADR 0023, slice 3). Each run is kept so the next run can be compared with it.
The report holds paths, line numbers and rule text only: never file contents, secrets or a folder path.
Waivers hang off the folder identity and the stable finding key, so they survive a re-analysis."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IdMixin


class DesignAnalysis(IdMixin, Base):
    __tablename__ = "design_analyses"
    __table_args__ = (
        CheckConstraint("source_kind IN ('project', 'folder', 'analysis')", name="source_kind"),
    )

    source_kind: Mapped[str] = mapped_column(String(10))
    source_label: Mapped[str] = mapped_column(String(200))
    # "local:" + SHA-256 of the resolved folder path, so the table never holds a path.
    identity: Mapped[str] = mapped_column(String(80), index=True)
    constraints: Mapped[dict] = mapped_column(JSONB, default=dict)
    report: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DesignFindingWaiver(IdMixin, Base):
    """The owner's decision to accept one finding, with a reason. Defects cannot be waived."""

    __tablename__ = "design_finding_waivers"
    __table_args__ = (UniqueConstraint("identity", "finding_key"),)

    identity: Mapped[str] = mapped_column(String(80), index=True)
    finding_key: Mapped[str] = mapped_column(String(60))
    rule_id: Mapped[str] = mapped_column(String(100))
    reason: Mapped[str] = mapped_column(Text)
    owner: Mapped[str] = mapped_column(String(100))
    waived_on: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
