# ruff: noqa: E501  (prose strings are one per line)
"""System design analysis API (ADR 0023, slice 2). One read-only call: it analyses the connected project,
registered folder or stored local analysis and returns the report. Nothing is written, run or sent."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import system_design as design_svc
from app.services.standards_adoption import source as source_svc

router = APIRouter(prefix="/system-design", tags=["system-design"])


class SourceIn(BaseModel):
    kind: Literal["project", "folder", "analysis"]
    id: uuid.UUID


class ConstraintsIn(BaseModel):
    """What only the owner knows. Every field is optional; an absent one means 'not stated'."""

    users: int | None = Field(default=None, gt=0, le=10_000_000_000)
    requests_per_second: float | None = Field(default=None, gt=0, le=10_000_000)
    availability_target_percent: float | None = Field(default=None, gt=0, lt=100)
    data_gb: float | None = Field(default=None, gt=0, le=1_000_000_000)


class AnalyseIn(BaseModel):
    source: SourceIn
    constraints: ConstraintsIn = Field(default_factory=ConstraintsIn)


@router.post("/analyse")
def analyse(body: AnalyseIn, db: Session = Depends(get_db)):
    snap = source_svc.load(db, body.source.kind, body.source.id, refresh=True)
    report = design_svc.analyse(
        snap.root, snap.facts, body.constraints.model_dump(exclude_none=True)
    )
    return {"source": {"kind": snap.kind, "id": snap.source_id, "label": snap.label}, **report}
