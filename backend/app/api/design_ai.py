"""Word export of unsaved specs and the AI layout draft and revision (ADR 0017, slice 2c).

Nothing here stores anything: an unsaved spec is rendered and returned, an AI reply is validated
and returned for the owner to Keep or Discard in the editor. The AI replies are labelled
'AI draft — awaiting review'. Word downloads are attachments with ``nosniff``.

Manual mode works as for every other AI feature: the first call returns
``{needs_manual: true, prompt}``; the owner runs the prompt in any chat tool and calls the same
endpoint again with the pasted answer in ``manual_response``."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError, not_found
from app.models import DesignSystem
from app.services import exports
from app.services.design_document import ai_draft
from app.services.design_render.docx import CHART_MODES, render_docx

router = APIRouter(tags=["design-ai"])
MAX_FEEDBACK = 100
DOCX_HEADERS = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}


# ---------------------------------------------------------------- shared helpers
def _checked(spec: dict) -> dict:
    from app.api.design_documents import _checked as checked  # lazy: avoids an import cycle

    return checked(spec)


def _theme(db: Session, design_system_id: uuid.UUID | None) -> dict | None:
    if design_system_id is None:
        return None
    ds = db.get(DesignSystem, design_system_id)
    if ds is None:
        raise not_found("Design system")
    return ds.theme


def _render(db: Session, spec: dict, theme: dict | None, charts: str, notes: bool):
    if charts not in CHART_MODES:
        raise AppError(422, "invalid_option", f"charts must be one of: {', '.join(CHART_MODES)}.")
    from app.services.design_render.html import RenderError

    try:
        return render_docx(db, spec, theme, charts=charts, notes=notes)
    except RenderError as e:  # the spec was checked first, so this is a defensive mapping
        raise AppError(422, "invalid_spec", "The page spec is not valid.", e.issues) from e


def docx_download(
    db: Session, spec: dict, theme: dict | None, charts: str, notes: bool, name: str
) -> Response:
    """The Word file as an attachment (also used by ``GET /design-documents/{id}/render``)."""
    blob, report = _render(db, spec, theme, charts, notes)
    filename = exports.filename(name, "docx")
    return Response(
        content=blob,
        media_type=exports.MIME["docx"],
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Export-Substitutions": str(len(report["substitutions"])),
            "X-Export-Warnings": str(len(report["warnings"])),
            **DOCX_HEADERS,
        },
    )


def docx_report(
    db: Session, spec: dict, theme: dict | None, charts: str, notes: bool, name: str
) -> dict:
    blob, report = _render(db, spec, theme, charts, notes)
    return {
        "filename": exports.filename(name, "docx"),
        "size_bytes": len(blob),
        "charts": charts,
        "report": report,
    }


# ---------------------------------------------------------------- Word, unsaved specs
class DocxIn(BaseModel):
    spec: dict
    design_system_id: uuid.UUID | None = None
    charts: Literal["native", "pictures"] = "native"
    notes: bool = False


@router.post("/design-documents/render-docx")
def render_docx_unsaved(body: DocxIn, db: Session = Depends(get_db)):
    """Word file for a spec that has not been kept (nothing is stored)."""
    spec = _checked(body.spec)
    return docx_download(
        db, spec, _theme(db, body.design_system_id), body.charts, body.notes, spec["title"]
    )


@router.post("/design-documents/docx-report")
def docx_report_unsaved(body: DocxIn, db: Session = Depends(get_db)):
    """The export report (substitutions and warnings) for an unsaved spec; no file is returned."""
    spec = _checked(body.spec)
    return docx_report(
        db, spec, _theme(db, body.design_system_id), body.charts, body.notes, spec["title"]
    )


@router.get("/design-documents/{doc_id}/docx-report")
def docx_report_saved(
    doc_id: uuid.UUID, charts: str = "native", notes: bool = False, db: Session = Depends(get_db)
):
    from app.api.design_documents import _get
    from app.api.design_documents import _theme as saved_theme

    doc = _get(db, doc_id)
    return docx_report(db, doc.spec, saved_theme(db, doc), charts, notes, doc.name)


# ---------------------------------------------------------------- AI
@router.get("/design-ai/status")
def ai_status(db: Session = Depends(get_db)):
    """Names the AI service and says whether it is on this computer, before anything is sent."""
    return ai_draft.service_info(db)


class DraftIn(BaseModel):
    instructions: str = Field(min_length=1, max_length=4000)
    design_system_id: uuid.UUID | None = None
    viewport: Literal["desktop", "tablet", "phone"] | None = None
    include_full_markdown: bool = False
    manual_response: str | None = Field(default=None, max_length=200_000)

    @field_validator("instructions")
    @classmethod
    def _text(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Describe the layout you want.")
        return v.strip()


@router.post("/design-documents/draft")
def draft(body: DraftIn, db: Session = Depends(get_db)):
    """A layout draft from the owner's instructions. Never stored; labelled for review."""
    ds = None
    if body.design_system_id:
        ds = db.get(DesignSystem, body.design_system_id)
        if ds is None:
            raise not_found("Design system")
    return ai_draft.draft(
        db,
        body.instructions,
        ds.theme if ds else None,
        viewport=body.viewport,
        markdown=ds.source_markdown if ds and body.include_full_markdown else None,
        manual_response=body.manual_response,
    )


class FeedbackIn(BaseModel):
    node_id: str | None = Field(default=None, max_length=60)
    screen: str | None = Field(default=None, max_length=60)
    text: str = Field(min_length=1, max_length=500)


class PinIn(BaseModel):
    """One pin from the prototype's exported feedback ({pins: [...]}); extra keys are ignored."""

    model_config = ConfigDict(extra="ignore")
    n: int | None = None
    screen: str | None = Field(default=None, max_length=60)
    node_id: str | None = Field(default=None, max_length=60)
    node_type: str | None = Field(default=None, max_length=40)
    text: str | None = Field(default=None, max_length=500)


class PinsExport(BaseModel):
    model_config = ConfigDict(extra="ignore")
    pins: list[PinIn] = Field(default_factory=list, max_length=MAX_FEEDBACK)


class ReviseIn(BaseModel):
    spec: dict
    feedback: list[FeedbackIn] = Field(default_factory=list, max_length=MAX_FEEDBACK)
    pins: PinsExport | list[PinIn] | None = None
    instructions: str | None = Field(default=None, max_length=4000)
    design_system_id: uuid.UUID | None = None
    manual_response: str | None = Field(default=None, max_length=200_000)

    @property
    def pin_list(self) -> list[PinIn]:
        if self.pins is None:
            return []
        return self.pins.pins if isinstance(self.pins, PinsExport) else self.pins

    @model_validator(mode="after")
    def _enough(self):
        pins = self.pin_list
        if len(self.feedback) + len(pins) > MAX_FEEDBACK:
            raise ValueError(f"At most {MAX_FEEDBACK} feedback items in total.")
        has_text = any(f.text.strip() for f in self.feedback) or any(
            (p.text or "").strip() for p in pins
        )
        if not has_text and not (self.instructions or "").strip():
            raise ValueError("Give feedback, pins with text, or instructions to revise by.")
        return self


@router.post("/design-documents/revise")
def revise(body: ReviseIn, db: Session = Depends(get_db)):
    """A revised spec from the current spec plus feedback. Never stored; the diff is returned."""
    spec = _checked(body.spec)
    items = ai_draft.feedback_items(body.feedback, body.pin_list)
    return ai_draft.revise(
        db,
        spec,
        items,
        (body.instructions or "").strip() or None,
        _theme(db, body.design_system_id),
        manual_response=body.manual_response,
    )
