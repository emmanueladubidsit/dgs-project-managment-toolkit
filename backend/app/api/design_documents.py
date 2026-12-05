"""Design documents, components and starters (ADR 0017, slice 2b). A page spec is untrusted JSON:
it is validated strictly before it is stored or rendered. ``/preview`` and ``/validate`` store
nothing (they back the owner's Discard); creating a document is the owner's Keep. HTML is
returned as JSON text for a sandboxed ``srcdoc`` iframe; downloads are attachments."""

import uuid

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError, not_found
from app.models import DesignDocument, DesignSystem
from app.services import exports
from app.services.design_document import (
    components_schema,
    get_starter,
    is_too_large,
    list_starters,
    normalise,
    validate_spec,
)
from app.services.design_document import images as design_images
from app.services.design_document.spec import MAX_SPEC_BYTES
from app.services.design_render import render_html
from app.services.design_render.tokens import default_theme
from app.services.design_system import frozen_copy

router = APIRouter(tags=["design-documents"])


class SpecIn(BaseModel):
    spec: dict


class PreviewIn(BaseModel):
    spec: dict
    design_system_id: uuid.UUID | None = None


class CreateIn(BaseModel):
    name: str = Field(max_length=120)
    spec: dict
    design_system_id: uuid.UUID | None = None


class PatchIn(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    spec: dict | None = None
    design_system_id: uuid.UUID | None = None


def _name(value: str) -> str:
    name = value.strip()
    if not name:
        raise AppError(422, "validation_error", "Give the document a name.")
    return name


def _checked(spec: dict) -> dict:
    """The normalised spec, or a 413 (too large) / 422 (invalid, with every path) error."""
    if is_too_large(spec):
        raise AppError(
            413, "spec_too_large", f"The page spec is over the {MAX_SPEC_BYTES // 1024} KB limit."
        )
    issues = validate_spec(spec)
    if issues:
        first = issues[0]
        raise AppError(
            422,
            "invalid_spec",
            f"The page spec has {len(issues)} problem(s); first: "
            f"{first['path']}: {first['message']}",
            issues,
        )
    return normalise(spec)


def _design_system(db: Session, ds_id: uuid.UUID) -> DesignSystem:
    ds = db.get(DesignSystem, ds_id)
    if ds is None:
        raise not_found("Design system")
    return ds


def _get(db: Session, doc_id: uuid.UUID) -> DesignDocument:
    doc = db.get(DesignDocument, doc_id)
    if doc is None:
        raise not_found("Document")
    return doc


def _attach(doc: DesignDocument, ds: DesignSystem) -> None:
    doc.design_system_id = ds.id
    doc.theme_snapshot = frozen_copy(ds.theme)
    doc.snapshot_name = ds.name


def _detached(doc: DesignDocument) -> bool:
    return doc.design_system_id is None and doc.snapshot_name is not None


def _counts(spec: dict) -> tuple[int, int]:
    n, stack = 0, [s["root"] for s in spec.get("screens", [])]
    while stack:
        node = stack.pop()
        n += 1
        stack.extend(node.get("children", []))
    return len(spec.get("screens", [])), n


def _ds_name(db: Session, doc: DesignDocument) -> str | None:
    if doc.design_system_id is not None:
        ds = db.get(DesignSystem, doc.design_system_id)
        return ds.name if ds else doc.snapshot_name
    return doc.snapshot_name


def _summary(db: Session, doc: DesignDocument) -> dict:
    screens, components = _counts(doc.spec)
    return {
        "id": str(doc.id),
        "name": doc.name,
        "design_system_id": str(doc.design_system_id) if doc.design_system_id else None,
        "design_system_name": _ds_name(db, doc),
        "detached": _detached(doc),
        "uses_defaults": doc.design_system_id is None and doc.snapshot_name is None,
        "title": doc.spec.get("title"),
        "screens": screens,
        "components": components,
        "created_at": doc.created_at,
        "updated_at": doc.updated_at,
    }


def _full(db: Session, doc: DesignDocument) -> dict:
    return {**_summary(db, doc), "spec": doc.spec}


def _theme(db: Session, doc: DesignDocument) -> dict:
    """Live theme while attached, otherwise the frozen snapshot."""
    if doc.design_system_id is not None:
        ds = db.get(DesignSystem, doc.design_system_id)
        if ds is not None:
            return ds.theme
    return doc.theme_snapshot


# ---------------------------------------------------------------- components and starters
@router.get("/design-components")
def components():
    return components_schema()


@router.get("/design-starters")
def starters():
    return list_starters()


@router.get("/design-starters/{starter_id}")
def starter(starter_id: str):
    found = get_starter(starter_id)
    if found is None:
        raise not_found("Starter")
    return found


# ---------------------------------------------------------------- validate and preview
@router.post("/design-documents/validate")
def validate(body: SpecIn):
    issues = validate_spec(body.spec)
    return {"ok": not issues, "errors": issues}


@router.post("/design-documents/preview")
def preview(body: PreviewIn, db: Session = Depends(get_db)):
    spec = _checked(body.spec)
    theme = _design_system(db, body.design_system_id).theme if body.design_system_id else None
    html, warnings = render_html(spec, theme, design_images.load_images(db, spec))
    return {"html": html, "warnings": warnings}


# ---------------------------------------------------------------- documents
@router.post("/design-documents", status_code=201)
def create(body: CreateIn, db: Session = Depends(get_db)):
    name = _name(body.name)
    spec = _checked(body.spec)
    image_rows = design_images.check_spec_images(db, spec, None)
    doc = DesignDocument(name=name, spec=spec, theme_snapshot={}, snapshot_name=None)
    if body.design_system_id:
        _attach(doc, _design_system(db, body.design_system_id))
    else:
        doc.theme_snapshot = frozen_copy(default_theme())
    db.add(doc)
    db.flush()
    design_images.attach_images(image_rows, doc.id)
    db.commit()
    db.refresh(doc)
    return _full(db, doc)


@router.get("/design-documents")
def list_all(db: Session = Depends(get_db)):
    rows = db.scalars(select(DesignDocument).order_by(DesignDocument.updated_at.desc()))
    return [_summary(db, d) for d in rows]


@router.get("/design-documents/{doc_id}")
def get_one(doc_id: uuid.UUID, db: Session = Depends(get_db)):
    return _full(db, _get(db, doc_id))


@router.patch("/design-documents/{doc_id}")
def update(doc_id: uuid.UUID, body: PatchIn, db: Session = Depends(get_db)):
    doc = _get(db, doc_id)
    fields = body.model_fields_set
    if body.name is not None:
        doc.name = _name(body.name)
    elif "name" in fields:
        raise AppError(422, "validation_error", "Give the document a name.")
    if body.spec is not None:
        new_spec = _checked(body.spec)
        design_images.attach_images(design_images.check_spec_images(db, new_spec, doc.id), doc.id)
        doc.spec = new_spec
    elif "spec" in fields:
        raise AppError(422, "validation_error", "The page spec cannot be empty.")
    if body.design_system_id is not None:
        _attach(doc, _design_system(db, body.design_system_id))
    elif "design_system_id" in fields:
        # Explicit null: detach; the frozen snapshot is kept and the document keeps rendering.
        doc.design_system_id = None
    elif doc.design_system_id is not None:
        ds = db.get(DesignSystem, doc.design_system_id)
        if ds is not None:
            _attach(doc, ds)  # attached: refresh the snapshot on each save
    db.commit()
    db.refresh(doc)
    return _full(db, doc)


@router.delete("/design-documents/{doc_id}", status_code=204)
def delete(doc_id: uuid.UUID, db: Session = Depends(get_db)):
    db.delete(_get(db, doc_id))
    db.commit()
    return Response(status_code=204)


@router.post("/design-documents/{doc_id}/duplicate", status_code=201)
def duplicate(doc_id: uuid.UUID, db: Session = Depends(get_db)):
    src = _get(db, doc_id)
    copy = DesignDocument(
        id=uuid.uuid4(),
        name=f"{src.name[:111]} (copy)",
        design_system_id=src.design_system_id,
        theme_snapshot=frozen_copy(src.theme_snapshot),
        snapshot_name=src.snapshot_name,
        spec=frozen_copy(src.spec),
    )
    db.add(copy)
    db.flush()
    # A picture belongs to one document, so the copy gets its own copies of the pictures.
    mapping = design_images.copy_images_for_duplicate(db, src.spec, copy.id)
    if mapping:
        new_spec = frozen_copy(src.spec)
        design_images.remap_image_ids(new_spec, mapping)
        copy.spec = new_spec
    db.commit()
    db.refresh(copy)
    return _full(db, copy)


@router.get("/design-documents/{doc_id}/render")
def render(
    doc_id: uuid.UUID,
    format: str = Query(default="html"),
    charts: str = Query(default="native"),
    notes: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    if format not in ("html", "docx"):
        raise AppError(422, "invalid_format", "Format must be html or docx.")
    doc = _get(db, doc_id)
    if format == "docx":
        from app.api.design_ai import docx_download  # Word export lives with the AI routes

        return docx_download(db, doc.spec, _theme(db, doc), charts, notes, doc.name)
    html, _warnings = render_html(
        doc.spec, _theme(db, doc), design_images.load_images(db, doc.spec)
    )
    name = exports.filename(doc.name, "html")
    return Response(
        content=html,
        media_type="text/html; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
