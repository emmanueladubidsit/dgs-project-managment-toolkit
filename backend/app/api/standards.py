# ruff: noqa: E501
"""Project standards adoption API (ADR 0020). recommend and preview (slice 1) only read the project
folder and store nothing. apply and undo (slice 2) are the only endpoints that write into a
project: one new folder, guarded by the confirmation token from the preview."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, StringConstraints, field_validator
from sqlalchemy.orm import Session

from app.db import get_db
from app.services.standards_adoption import apply as apply_svc
from app.services.standards_adoption import preview as preview_svc
from app.services.standards_adoption import progress as progress_svc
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


class ApplyIn(PreviewIn):
    confirmation_token: str = Field(min_length=10, max_length=2000)
    confirm: bool = False


class UndoIn(BaseModel):
    source: SourceIn
    folder_name: str = Field(max_length=100)
    confirm: bool = False


@router.post("/apply", status_code=201)
def apply(body: ApplyIn, db: Session = Depends(get_db)):
    """The only write path into a project (ADR 0020, slice 2): re-builds the preview on the
    server, checks the confirmation token and creates the one new folder (plus ticked, absent
    root pointer files) atomically. Refuses if the folder or file name already exists."""
    return apply_svc.apply(
        db,
        {
            "source_kind": body.source.kind, "source_id": body.source.id,
            "selected": list(body.selected), "folder_name": body.folder_name,
            "pointer_files": list(body.pointer_files), "agent_targets": list(body.agent_targets),
            "token": body.confirmation_token, "confirm": body.confirm,
        },
    )  # fmt: skip


@router.post("/undo")
def undo(body: UndoIn, db: Session = Depends(get_db)):
    """Removes only the files the manifest lists whose SHA-256 still matches; edited and extra
    files are left and reported. Needs its own confirmation."""
    return apply_svc.undo(db, body.source.kind, body.source.id, body.folder_name, body.confirm)


class ProgressIn(BaseModel):
    source: SourceIn
    folder_name: str = Field(max_length=100)


@router.post("/progress")
def progress(body: ProgressIn, db: Session = Depends(get_db)):
    """Re-reviews the project and compares it with the adopted folder's review-baseline.json
    (new / fixed / still open) and reads each plan step against the review. Reads only."""
    return progress_svc.progress(db, body.source.kind, body.source.id, body.folder_name)
