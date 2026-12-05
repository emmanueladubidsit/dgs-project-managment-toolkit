"""Repository analyzer API (ADR 0013, 0015). Creating an analysis returns at once (202); the
page polls the record while it runs. The source is a public GitHub repository ({url}) or a local
folder read in place ({source: "local", path, allow_ai}). Drafted sections are AI drafts awaiting
review; findings are rule-based only."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError, conflict, not_found
from app.models.repo_analysis import RUNNING_STATUSES, RepoAnalysis, RepoCodeGraph
from app.services import privacy
from app.services import repo_analyzer as svc
from app.services.repo_analyzer import codemap, review_docs, waivers
from app.services.repo_analyzer.ai_gate import ai_notice
from app.services.repo_analyzer.review import roadmap

router = APIRouter(tags=["repo-analyses"])


class AnalysisIn(BaseModel):
    """Either {url} (public GitHub) or {source: "local", path, allow_ai}."""

    url: str | None = Field(default=None, max_length=300)
    source: Literal["github", "local"] | None = None
    path: str | None = Field(default=None, max_length=1000)
    allow_ai: bool = False

    @model_validator(mode="after")
    def _one_source(self):
        local = self.source == "local"
        if local and not (self.path and self.path.strip()):
            raise ValueError("Enter the folder path.")
        if not local and not self.url:
            raise ValueError("Enter a GitHub repository link, or choose a local folder.")
        if local and self.url:
            raise ValueError("Send either a url or a local path, not both.")
        if not local and (self.path or self.allow_ai):
            raise ValueError("path and allow_ai apply only to a local folder.")
        return self


class PasteIn(BaseModel):
    manual_response: str = Field(min_length=1, max_length=200_000)


class AnswerIn(BaseModel):
    choice: int = Field(ge=0, le=9)


class ProgressIn(BaseModel):
    """Only the nodes opened can be reported. XP, level and quest progress are computed by the
    server; any other field sent (xp, level, quiz_results, quest_steps) is ignored."""

    visited: list[Annotated[str, StringConstraints(max_length=600)]] = Field(
        default_factory=list, max_length=20000
    )


class AnalysisSummary(BaseModel):
    """List fields. A local folder shows only its display name (`source_label`)."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    url: str
    owner: str
    repo: str
    commit_sha: str | None
    status: str
    error: str | None
    created_at: datetime
    finished_at: datetime | None
    source_kind: str
    source_label: str | None
    review_status: str
    ai_consent: bool


class AnalysisOut(AnalysisSummary):
    """Detail view: the only place the full local path appears."""

    facts: dict
    sections: dict
    integration_hints: list
    prompt_pack: dict | None
    local_path: str | None = None
    ai_notice: dict | None = None
    verdict: dict | None = None  # ADR 0019 A: from the open findings, with waivers applied
    comparison: dict | None = None  # against the previous review of the same repository


class WaiverIn(BaseModel):
    reason: str = Field(min_length=1, max_length=waivers.MAX_REASON)
    owner: str | None = Field(default=None, max_length=100)


def _get(db: Session, analysis_id: uuid.UUID) -> RepoAnalysis:
    row = db.get(RepoAnalysis, analysis_id)
    if not row:
        raise not_found("Repository analysis")
    return row


def _detail(db: Session, row: RepoAnalysis) -> AnalysisOut:
    out = AnalysisOut.model_validate(row)
    if row.source_kind == "local":
        out.ai_notice = ai_notice(db, row.ai_consent)
    review_state = waivers.state(db, row)
    if review_state:
        out.verdict, out.comparison = review_state["verdict"], review_state["comparison"]
    return out


@router.post("/repo-analyses", response_model=AnalysisOut, status_code=202)
def create_analysis(body: AnalysisIn, db: Session = Depends(get_db)):
    if body.source == "local":
        row = svc.create_local_analysis(db, body.path or "", body.allow_ai)
    else:
        row = svc.create_analysis(db, body.url or "")
    svc.start_in_background(row.id)
    return _detail(db, row)


@router.get("/repo-analyses", response_model=list[AnalysisSummary])
def list_analyses(db: Session = Depends(get_db)):
    svc.fail_stale(db)
    return db.scalars(
        select(RepoAnalysis).order_by(RepoAnalysis.created_at.desc()).limit(200)
    ).all()


@router.get("/repo-analyses/{analysis_id}", response_model=AnalysisOut)
def get_analysis(analysis_id: uuid.UUID, db: Session = Depends(get_db)):
    svc.fail_stale(db)
    return _detail(db, _get(db, analysis_id))


@router.post("/repo-analyses/{analysis_id}/paste", response_model=AnalysisOut)
def paste_answer(analysis_id: uuid.UUID, body: PasteIn, db: Session = Depends(get_db)):
    return _detail(db, svc.paste_answer(db, _get(db, analysis_id), body.manual_response))


@router.delete("/repo-analyses/{analysis_id}", status_code=204)
def delete_analysis(analysis_id: uuid.UUID, db: Session = Depends(get_db)):
    row = _get(db, analysis_id)
    if row.status in RUNNING_STATUSES:
        raise conflict("Wait for the analysis to finish before deleting it.", "analysis_running")
    db.delete(row)
    db.commit()
    return Response(status_code=204)


# ------------------------------------------------------------------ code map (ADR 0014)
@router.get("/repo-analyses/{analysis_id}/graph")
def get_graph(analysis_id: uuid.UUID, db: Session = Depends(get_db)):
    return codemap.public_graph(db, analysis_id)


@router.post("/repo-analyses/{analysis_id}/quiz/{question_id}/answer")
def answer_quiz(
    analysis_id: uuid.UUID, question_id: str, body: AnswerIn, db: Session = Depends(get_db)
):
    return codemap.answer_quiz(db, analysis_id, question_id, body.choice)


@router.get("/repo-analyses/{analysis_id}/progress")
def get_progress(analysis_id: uuid.UUID, db: Session = Depends(get_db)):
    return codemap.get_progress(db, analysis_id)


@router.put("/repo-analyses/{analysis_id}/progress")
def put_progress(analysis_id: uuid.UUID, body: ProgressIn, db: Session = Depends(get_db)):
    return codemap.save_progress(db, analysis_id, body.visited)


@router.post("/repo-analyses/{analysis_id}/explanations/paste")
def paste_explanations(analysis_id: uuid.UUID, body: PasteIn, db: Session = Depends(get_db)):
    return codemap.paste_explanations(db, analysis_id, body.manual_response)


# ------------------------------------------------------------------ review (ADR 0015)
def _ready_review(row: RepoAnalysis) -> dict:
    if row.review_status == "unavailable":
        raise conflict(
            (row.review or {}).get("reason") or "The review could not be completed.",
            "review_unavailable",
        )
    if row.review_status != "ready":
        raise conflict("The review is not ready yet.", "review_not_ready")
    return row.review


@router.get("/repo-analyses/{analysis_id}/review")
def get_review(analysis_id: uuid.UUID, db: Session = Depends(get_db)):
    """Findings, counts by severity and category, limitations. There is no overall score."""
    svc.fail_stale(db)
    row = _get(db, analysis_id)
    review = _ready_review(row)
    review_state = waivers.state(db, row) or {}
    findings = review_state.get("findings", review.get("findings", []))
    return {
        **review,
        "findings": findings,
        "verdict": review_state.get("verdict"),
        "comparison": review_state.get("comparison"),
        "roadmap": roadmap.proposal([f for f in findings if not f.get("waiver")]),
        "source_kind": row.source_kind,
        "source_label": row.source_label,
        "analysis_status": row.status,
    }


@router.put("/repo-analyses/{analysis_id}/review/findings/{key}/waiver")
def waive_finding(
    analysis_id: uuid.UUID,
    key: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{24}(-\d{1,3})?$")],
    body: WaiverIn,
    db: Session = Depends(get_db),
):
    """Accept or waive a finding with a reason (the owner defaults to 'owner'). A defect cannot
    be waived (409 defect_not_waivable). Returns the new verdict and comparison."""
    row = _get(db, analysis_id)
    _ready_review(row)
    waivers.waive(db, row, key, body.reason, body.owner)
    new = waivers.state(db, row) or {}
    return {"verdict": new.get("verdict"), "comparison": new.get("comparison")}


@router.delete("/repo-analyses/{analysis_id}/review/findings/{key}/waiver")
def unwaive_finding(
    analysis_id: uuid.UUID,
    key: Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{24}(-\d{1,3})?$")],
    db: Session = Depends(get_db),
):
    row = _get(db, analysis_id)
    _ready_review(row)
    waivers.unwaive(db, row, key)
    new = waivers.state(db, row) or {}
    return {"verdict": new.get("verdict"), "comparison": new.get("comparison")}


@router.get("/repo-analyses/{analysis_id}/review/export")
def export_review(
    analysis_id: uuid.UUID,
    format: Literal["docx", "pptx", "md", "pdf"] = Query(default="docx"),
    db: Session = Depends(get_db),
):
    """The review as a document (generated on demand, nothing stored). Filenames carry the
    folder's display name only."""
    svc.fail_stale(db)
    row = _get(db, analysis_id)
    _ready_review(row)
    if row.status != "done":
        raise conflict("Wait for the analysis to finish before exporting.", "review_not_ready")
    graph = db.scalar(select(RepoCodeGraph).where(RepoCodeGraph.analysis_id == analysis_id))
    doc = review_docs.build(row, graph, waivers.state(db, row))
    try:
        content = review_docs.render(format, doc, lambda text: privacy.clean(db, text) or "")
    except Exception as e:  # noqa: BLE001 — a document failure must not leak details
        raise AppError(500, "export_failed", "The review document could not be generated.") from e
    name = review_docs.exports.filename(doc.title, format)
    return Response(
        content,
        media_type=review_docs.MIME[format],
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
