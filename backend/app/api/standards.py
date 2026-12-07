# ruff: noqa: E501
"""Project standards adoption API (ADR 0020, slice 1): review, recommendations and a preview.
Both endpoints are POST because they take a body and run a review, but neither changes anything:
the project folder is only read and nothing is stored. Applying is slice 2."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy.orm import Session

from app.db import get_db
from app.services.standards_adoption import preview as preview_svc
from app.services.standards_adoption import source as source_svc

router = APIRouter(prefix="/standards", tags=["standards"])

AgentTarget = Literal["claude_code", "generic"]
PointerFile = Literal["CLAUDE.md", "AGENTS.md"]
RecommendationId = Annotated[str, StringConstraints(pattern=r"^std\.[a-z_]{1,60}$")]


class SourceIn(BaseModel):
    """project: the project's connected codebase folder (id = project id); folder: a registered
    document folder; analysis: a finished local repository analysis (its stored review is used)."""

    kind: Literal["project", "folder", "analysis"]
    id: uuid.UUID


class RecommendIn(BaseModel):
    source: SourceIn
    agent_targets: list[AgentTarget] = Field(
        default_factory=lambda: ["claude_code", "generic"], min_length=1, max_length=2
    )

    @field_validator("agent_targets")
    @classmethod
    def _unique(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("List each agent target once.")
        return value


class PreviewIn(RecommendIn):
    selected: list[RecommendationId] = Field(default_factory=list, max_length=40)
    folder_name: str | None = Field(default=None, max_length=100)
    pointer_files: list[PointerFile] = Field(default_factory=list, max_length=2)

    @field_validator("selected", "pointer_files")
    @classmethod
    def _no_repeats(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("List each item once.")
        return value


@router.post("/recommend")
def recommend(body: RecommendIn, db: Session = Depends(get_db)):
    """Runs the read-only review of the source and returns the stack, the conventions the
    project already has and the recommendations for the gaps found."""
    snap = source_svc.load(db, body.source.kind, body.source.id, refresh=True)
    return preview_svc.recommend_view(snap, list(body.agent_targets))


@router.post("/preview")
def preview(body: PreviewIn, db: Session = Depends(get_db)):
    """The exact files that would be written, with their full text and SHA-256, and a
    confirmation token bound to the project, folder name and content. Writes nothing."""
    snap = source_svc.load(db, body.source.kind, body.source.id, refresh=False)
    return preview_svc.build_preview(
        snap,
        list(body.selected),
        body.folder_name,
        list(body.pointer_files),
        list(body.agent_targets),
    )
