"""Repository analyses (ADR 0013, 0015): rule-based facts, a rule-based review and drafts for a
person to review. The source is a public GitHub repository or a local folder read in place.
Never stores source code, secret values or author names."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IdMixin

STATUSES = (
    "queued", "cloning", "analysing", "mapping", "reviewing", "drafting", "done", "failed"
)  # fmt: skip
RUNNING_STATUSES = ("queued", "cloning", "analysing", "mapping", "reviewing", "drafting")
SOURCE_KINDS = ("github", "local")
REVIEW_STATUSES = ("pending", "ready", "unavailable")


class RepoAnalysis(IdMixin, Base):
    __tablename__ = "repo_analyses"

    url: Mapped[str] = mapped_column(String(300))
    owner: Mapped[str] = mapped_column(String(100), index=True)
    repo: Mapped[str] = mapped_column(String(100))
    commit_sha: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="queued", index=True)
    error: Mapped[str | None] = mapped_column(Text)
    facts: Mapped[dict] = mapped_column(JSONB, default=dict)
    sections: Mapped[dict] = mapped_column(JSONB, default=dict)
    integration_hints: Mapped[list] = mapped_column(JSONB, default=list)
    prompt_pack: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now().astimezone(), index=True
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )  # last status change
    # ADR 0015 — local folders and the review layer (all additive; existing rows are 'github').
    source_kind: Mapped[str] = mapped_column(
        String(10), default="github", server_default="github", index=True
    )
    source_label: Mapped[str | None] = mapped_column(String(200))  # display name only
    local_path: Mapped[str | None] = mapped_column(Text)  # detail view only, never in lists
    ai_consent: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    review: Mapped[dict] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )  # findings, counts, limitations (never source code or secret values)
    review_status: Mapped[str] = mapped_column(
        String(20), default="pending", server_default="pending"
    )


class RepoCodeGraph(IdMixin, Base):
    """Code map of one analysis (ADR 0014): names, signatures and first docstring lines only —
    never bodies, whole files or author names. Deleted with its analysis."""

    __tablename__ = "repo_code_graphs"

    analysis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("repo_analyses.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[str] = mapped_column(String(20), default="ready")  # ready | unavailable
    reason: Mapped[str | None] = mapped_column(Text)
    graph: Mapped[dict] = mapped_column(JSONB, default=dict)  # {nodes, edges}
    stats: Mapped[dict] = mapped_column(JSONB, default=dict)
    truncated: Mapped[dict] = mapped_column(JSONB, default=dict)
    quests: Mapped[list] = mapped_column(JSONB, default=list)
    quiz: Mapped[list] = mapped_column(JSONB, default=list)  # includes answers; server-side only
    ai: Mapped[dict] = mapped_column(JSONB, default=dict)  # AI explanation drafts + prompt pack
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now().astimezone()
    )


class RepoExplorerProgress(IdMixin, Base):
    """Explorer progress of one analysis. XP and level are computed on the server."""

    __tablename__ = "repo_explorer_progress"

    analysis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("repo_analyses.id", ondelete="CASCADE"), unique=True
    )
    visited: Mapped[list] = mapped_column(JSONB, default=list)
    quest_steps: Mapped[dict] = mapped_column(JSONB, default=dict)
    quiz_results: Mapped[dict] = mapped_column(JSONB, default=dict)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    level: Mapped[int] = mapped_column(Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now().astimezone(),
        onupdate=lambda: datetime.now().astimezone(),
    )


class RepoFindingWaiver(IdMixin, Base):
    """A waiver of one review finding (ADR 0019 A). Keyed by repository identity and the stable
    finding key, not by analysis, so it survives a re-review and deleting an analysis. Holds the
    owner's reason only — never source text. Defects cannot be waived (enforced by the API)."""

    __tablename__ = "repo_finding_waivers"
    __table_args__ = (
        UniqueConstraint("source_kind", "repo_identity", "finding_key"),
        CheckConstraint("source_kind IN ('github', 'local')", name="source_kind"),
    )

    source_kind: Mapped[str] = mapped_column(String(10))
    # GitHub: the canonical repository URL. Local: "local:" + SHA-256 of the folder path, so the
    # table never holds a path.
    repo_identity: Mapped[str] = mapped_column(String(300), index=True)
    finding_key: Mapped[str] = mapped_column(String(40))
    rule_id: Mapped[str] = mapped_column(String(100))
    reason: Mapped[str] = mapped_column(Text)
    owner: Mapped[str] = mapped_column(String(100))
    waived_on: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now().astimezone()
    )
