"""AI use register (ADR 0022, slice 2): the owner's own judgements about each AI use, and an
append-only history of decisions. Never holds prompts, code or secrets."""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IdMixin, TimestampMixin


class AiUse(IdMixin, TimestampMixin, Base):
    __tablename__ = "ai_uses"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('workspace_feature', 'agent_on_project', 'external_tool', 'other')",
            name="kind",
        ),
        CheckConstraint(
            "capability_class IS NULL "
            "OR capability_class IN ('generative', 'agentic', 'declarative')",
            name="capability_class",
        ),
        CheckConstraint(
            "autonomy_level IS NULL OR autonomy_level BETWEEN 1 AND 6", name="autonomy_level"
        ),
        CheckConstraint("status IN ('draft', 'assessed')", name="status"),
    )

    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, default="")
    kind: Mapped[str] = mapped_column(String(30), default="other")
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    repo_analysis_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("repo_analyses.id", ondelete="SET NULL"), nullable=True
    )
    capability_class: Mapped[str | None] = mapped_column(String(20), nullable=True)
    autonomy_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # {dimension id: {score 1..5, label, reason}}; an unscored dimension is absent.
    scores: Mapped[dict] = mapped_column(JSONB, default=dict)
    criticality_total: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tier: Mapped[str] = mapped_column(String(15), default="incomplete")
    guardrails: Mapped[dict] = mapped_column(JSONB, default=dict)
    override_controls: Mapped[dict] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(10), default="draft")


class AiUseDecision(IdMixin, Base):
    """Append-only: no API update or delete; only deleting its AI use removes a row."""

    __tablename__ = "ai_use_decisions"
    __table_args__ = (
        CheckConstraint(
            "outcome IN ('approve', 'approve_with_conditions', 'pilot', "
            "'restrict', 'extend', 'stop')",
            name="outcome",
        ),
    )

    ai_use_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_uses.id", ondelete="CASCADE"), index=True
    )
    outcome: Mapped[str] = mapped_column(String(30))
    conditions: Mapped[str] = mapped_column(Text, default="")
    reason: Mapped[str] = mapped_column(Text)
    decided_by: Mapped[str] = mapped_column(String(100), default="owner")
    decided_on: Mapped[date] = mapped_column(Date)
    review_by: Mapped[date | None] = mapped_column(Date, nullable=True)
    snapshot: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
