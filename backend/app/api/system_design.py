# ruff: noqa: E501  (prose strings are one per line)
"""System design analysis API (ADR 0023). `analyse` reads the connected project, registered folder or stored local
analysis, keeps the report (paths and rule text only) and returns it with waivers and the comparison with the
previous run. Waiving a finding and exporting are the other calls. The analysed folder is never written."""

import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.services import exports, privacy
from app.services import system_design as design_svc
from app.services.standards_adoption import source as source_svc
from app.services.system_design import documents, state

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


class WaiverIn(BaseModel):
    reason: str = Field(min_length=1, max_length=state.MAX_REASON)
    owner: str | None = Field(default=None, max_length=100)


@router.post("/analyse")
def analyse(body: AnalyseIn, db: Session = Depends(get_db)):
    snap = source_svc.load(db, body.source.kind, body.source.id, refresh=True)
    owner = body.constraints.model_dump(exclude_none=True)
    report = design_svc.analyse(snap.root, snap.facts, owner)
    report["source"] = {"kind": snap.kind, "id": snap.source_id, "label": snap.label}
    row = state.save(db, snap.kind, snap.label, snap.root, report["constraints"], report)
    return state.state(db, row)


@router.get("/analyses")
def analyses(db: Session = Depends(get_db)):
    return {"items": state.listing(db)}


@router.get("/analyses/{analysis_id}")
def analysis(analysis_id: uuid.UUID, db: Session = Depends(get_db)):
    return state.state(db, state.get(db, analysis_id))


@router.put("/analyses/{analysis_id}/findings/{key}/waiver")
def waive(analysis_id: uuid.UUID, key: str, body: WaiverIn, db: Session = Depends(get_db)):
    row = state.get(db, analysis_id)
    state.waive(db, row, key, body.reason, body.owner)
    return state.state(db, row)


@router.delete("/analyses/{analysis_id}/findings/{key}/waiver")
def unwaive(analysis_id: uuid.UUID, key: str, db: Session = Depends(get_db)):
    row = state.get(db, analysis_id)
    state.unwaive(db, row, key)
    return state.state(db, row)


Format = Literal["docx", "pdf", "pptx", "md"]
MIME = {**exports.MIME, "md": "text/markdown; charset=utf-8"}
HEADERS = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}


@router.get("/analyses/{analysis_id}/export")
def export(
    analysis_id: uuid.UUID, format: Format = Query(default="docx"), db: Session = Depends(get_db)
):
    report = state.state(db, state.get(db, analysis_id))
    title, sub, md = documents.build(report, date.today())
    title, md = privacy.clean(db, title) or "", privacy.clean(db, md) or ""
    try:
        content = md.encode() if format == "md" else exports.render(format, title, md, sub)
    except Exception as e:  # noqa: BLE001 - a document failure must not leak details
        raise AppError(500, "export_failed", "The document could not be generated.") from e
    name = exports.filename(title, format)
    return Response(
        content,
        media_type=MIME[format],
        headers={"Content-Disposition": f'attachment; filename="{name}"', **HEADERS},
    )
