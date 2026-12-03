"""Design systems (ADR 0017, slice 2a). The Markdown is untrusted: it is parsed by a
deterministic reader into an allow-listed theme and a report. ``/preview`` stores nothing (it
backs the owner's Discard); creating a design system is the owner's Keep."""

import uuid

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError, not_found
from app.models import DesignSystem
from app.services.design_system import MAX_MARKDOWN_BYTES, analyse

router = APIRouter(prefix="/design-systems", tags=["design-systems"])


def _check_markdown(markdown: str) -> str:
    if not markdown.strip():
        raise AppError(422, "validation_error", "Paste the design-system Markdown first.")
    try:
        size = len(markdown.encode("utf-8"))
    except UnicodeEncodeError:
        raise AppError(
            422, "invalid_markdown", "The text contains characters that cannot be stored."
        ) from None
    if size > MAX_MARKDOWN_BYTES:
        raise AppError(
            413,
            "markdown_too_large",
            f"The Markdown is {size // 1024} KB; the limit is {MAX_MARKDOWN_BYTES // 1024} KB. "
            "Remove sections you do not need and try again.",
        )
    if "\x00" in markdown:
        raise AppError(422, "invalid_markdown", "The text contains binary data (NUL characters).")
    return markdown


def _name(value: str) -> str:
    name = value.strip()
    if not name:
        raise AppError(422, "validation_error", "Give the design system a name.")
    return name


class PreviewIn(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    markdown: str


class CreateIn(BaseModel):
    name: str = Field(max_length=120)
    markdown: str


class PatchIn(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    markdown: str | None = None


def _full(ds: DesignSystem) -> dict:
    return {
        "id": str(ds.id),
        "name": ds.name,
        "source_markdown": ds.source_markdown,
        "theme": ds.theme,
        "report": ds.report,
        "created_at": ds.created_at,
        "updated_at": ds.updated_at,
    }


def _summary(ds: DesignSystem) -> dict:
    cov = ds.report.get("coverage", {})
    return {
        "id": str(ds.id),
        "name": ds.name,
        "created_at": ds.created_at,
        "updated_at": ds.updated_at,
        "counts": {
            "stated": cov.get("stated", 0),
            "default": cov.get("default", 0),
            "warnings": len(ds.report.get("warnings", [])),
            "extra_colours": len(ds.theme.get("colors", {}).get("extra", [])),
            "has_dark": bool(ds.theme.get("colors", {}).get("dark")),
        },
    }


def _get(db: Session, design_system_id: uuid.UUID) -> DesignSystem:
    ds = db.get(DesignSystem, design_system_id)
    if ds is None:
        raise not_found("Design system")
    return ds


@router.post("/preview")
def preview(body: PreviewIn):
    theme, report = analyse(_check_markdown(body.markdown))
    return {"theme": theme, "report": report}


@router.post("", status_code=201)
def create(body: CreateIn, db: Session = Depends(get_db)):
    name = _name(body.name)
    markdown = _check_markdown(body.markdown)
    theme, report = analyse(markdown)
    ds = DesignSystem(name=name, source_markdown=markdown, theme=theme, report=report)
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return _full(ds)


@router.get("")
def list_all(db: Session = Depends(get_db)):
    rows = db.scalars(select(DesignSystem).order_by(DesignSystem.updated_at.desc()))
    return [_summary(ds) for ds in rows]


@router.get("/{design_system_id}")
def get_one(design_system_id: uuid.UUID, db: Session = Depends(get_db)):
    return _full(_get(db, design_system_id))


@router.get("/{design_system_id}/theme")
def get_theme(design_system_id: uuid.UUID, db: Session = Depends(get_db)):
    return _get(db, design_system_id).theme


@router.get("/{design_system_id}/report")
def get_report(design_system_id: uuid.UUID, db: Session = Depends(get_db)):
    return _get(db, design_system_id).report


@router.patch("/{design_system_id}")
def update(design_system_id: uuid.UUID, body: PatchIn, db: Session = Depends(get_db)):
    ds = _get(db, design_system_id)
    fields = body.model_fields_set
    if body.name is not None:
        ds.name = _name(body.name)
    elif "name" in fields:
        raise AppError(422, "validation_error", "Give the design system a name.")
    if body.markdown is not None:
        markdown = _check_markdown(body.markdown)
        if markdown != ds.source_markdown:
            ds.source_markdown = markdown
            ds.theme, ds.report = analyse(markdown)
    elif "markdown" in fields:
        raise AppError(422, "validation_error", "Paste the design-system Markdown first.")
    db.commit()
    db.refresh(ds)
    return _full(ds)


@router.delete("/{design_system_id}", status_code=204)
def delete(design_system_id: uuid.UUID, db: Session = Depends(get_db)):
    """Deleted at any time. Documents (a later slice) keep a frozen theme copy
    (``services.design_system.frozen_copy``), so nothing else depends on this row."""
    db.delete(_get(db, design_system_id))
    db.commit()
    return Response(status_code=204)
