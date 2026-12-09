"""AI use register (ADR 0022, slice 2): record each AI use, score its criticality, and keep an
append-only history of decisions. The owner confirms every score; nothing is scored automatically.
Free text goes through the privacy filter; prompts, code and secrets are never stored."""

import uuid
from collections import Counter
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError, bad_request, conflict, not_found
from app.models import AiUse, AiUseDecision, Project, RepoAnalysis
from app.services import exports, privacy
from app.services.ai_governance import documents, evidence
from app.services.ai_governance import reference as ref
from app.services.ai_governance.scoring import INCOMPLETE, assess
from app.services.ai_governance.starters import starters

router = APIRouter(prefix="/ai-governance", tags=["ai-governance"])

MAX_NAME = 120
MAX_DESCRIPTION = 2000
MAX_REASON = 500  # one score's reason
MAX_DECISION_TEXT = 2000
MAX_DECIDED_BY = 100


def _invalid(field: str, message: str) -> AppError:
    return AppError(
        422, "validation_error", message, details=[{"field": field, "message": message}]
    )


class ScoreIn(BaseModel):
    score: int = Field(ge=ref.MIN_SCORE, le=ref.MAX_SCORE)
    label: str = "unresolved"
    reason: str = Field(default="", max_length=MAX_REASON)


class UseIn(BaseModel):
    name: str = Field(max_length=MAX_NAME)
    description: str = Field(default="", max_length=MAX_DESCRIPTION)
    kind: str = "other"
    project_id: uuid.UUID | None = None
    repo_analysis_id: uuid.UUID | None = None
    capability_class: str | None = None
    autonomy_level: int | None = Field(default=None, ge=1, le=6)
    scores: dict[str, ScoreIn] = Field(default_factory=dict)
    guardrails: dict[str, bool] = Field(default_factory=dict)
    override_controls: dict[str, bool] = Field(default_factory=dict)


class UsePatch(BaseModel):
    """Only supplied fields change; `scores` and the two flag maps replace the whole map."""

    name: str | None = Field(default=None, max_length=MAX_NAME)
    description: str | None = Field(default=None, max_length=MAX_DESCRIPTION)
    kind: str | None = None
    project_id: uuid.UUID | None = None
    repo_analysis_id: uuid.UUID | None = None
    capability_class: str | None = None
    autonomy_level: int | None = Field(default=None, ge=1, le=6)
    scores: dict[str, ScoreIn] | None = None
    guardrails: dict[str, bool] | None = None
    override_controls: dict[str, bool] | None = None


class EvidenceApplyIn(BaseModel):
    suggestion_ids: list[str] = Field(min_length=1, max_length=20)


class DecisionIn(BaseModel):
    outcome: str
    reason: str = Field(max_length=MAX_DECISION_TEXT)
    conditions: str = Field(default="", max_length=MAX_DECISION_TEXT)
    decided_by: str = Field(default="owner", max_length=MAX_DECIDED_BY)
    decided_on: date | None = None
    review_by: date | None = None


# ---------------------------------------------------------------- helpers
def _text(db: Session, value: str, limit: int) -> str:
    return (privacy.clean(db, value.strip(), limit) or "").strip()


def _name(db: Session, value: str) -> str:
    name = _text(db, value, MAX_NAME)
    if not name:
        raise _invalid("name", "Give the AI use a name.")
    return name


def _one_of(field: str, value: str | None, allowed, *, nullable: bool = False) -> str | None:
    if value is None and nullable:
        return None
    if value not in allowed:
        raise _invalid(field, f"{field} must be one of: {', '.join(allowed)}.")
    return value


def _scores(db: Session, raw: dict[str, ScoreIn]) -> dict:
    out: dict = {}
    for key, entry in raw.items():
        if key not in ref.DIMENSION_IDS:
            raise _invalid(f"scores.{key}", f"'{key}' is not one of the ten dimensions.")
        if entry.label not in ref.EVIDENCE_LABELS:
            raise _invalid(
                f"scores.{key}.label",
                f"label must be one of: {', '.join(ref.EVIDENCE_LABELS)}.",
            )
        out[key] = {
            "score": entry.score,
            "label": entry.label,
            "reason": _text(db, entry.reason, MAX_REASON),
        }
    return out


def _flags(field: str, raw: dict[str, bool], allowed: tuple[str, ...]) -> dict:
    for key in raw:
        if key not in allowed:
            raise _invalid(f"{field}.{key}", f"'{key}' is not a known {field} id.")
    return dict(raw)


def _links(db: Session, project_id: uuid.UUID | None, analysis_id: uuid.UUID | None) -> None:
    if project_id is not None and db.get(Project, project_id) is None:
        raise _invalid("project_id", "That project does not exist.")
    if analysis_id is not None and db.get(RepoAnalysis, analysis_id) is None:
        raise _invalid("repo_analysis_id", "That repository analysis does not exist.")


def _recompute(use: AiUse) -> None:
    result = assess(use.scores)
    use.criticality_total = result["total"]
    use.tier = result["tier"]
    use.status = (
        "assessed"
        if result["complete"] and use.capability_class and use.autonomy_level
        else "draft"
    )


def _get(db: Session, use_id: uuid.UUID) -> AiUse:
    use = db.get(AiUse, use_id)
    if use is None:
        raise not_found("AI use")
    return use


def _decisions(db: Session, use_id: uuid.UUID) -> list[AiUseDecision]:
    return list(
        db.scalars(
            select(AiUseDecision)
            .where(AiUseDecision.ai_use_id == use_id)
            .order_by(AiUseDecision.created_at.desc(), AiUseDecision.id)
        )
    )


def _decision(d: AiUseDecision) -> dict:
    return {
        "id": str(d.id),
        "ai_use_id": str(d.ai_use_id),
        "outcome": d.outcome,
        "outcome_name": ref.OUTCOMES[d.outcome],
        "conditions": d.conditions,
        "reason": d.reason,
        "decided_by": d.decided_by,
        "decided_on": d.decided_on,
        "review_by": d.review_by,
        "snapshot": d.snapshot,
        "created_at": d.created_at,
    }


def _snapshot(use: AiUse) -> dict:
    result = assess(use.scores)
    return {
        "scores": use.scores,
        "total": result["total"],
        "tier": result["tier"],
        "autonomy_level": use.autonomy_level,
        "capability_class": use.capability_class,
        "guardrails": use.guardrails,
        "override_controls": use.override_controls,
        "weak_evidence_count": result["weak_evidence_count"],
    }


def _base(use: AiUse) -> dict:
    return {
        "id": str(use.id),
        "name": use.name,
        "description": use.description,
        "kind": use.kind,
        "project_id": str(use.project_id) if use.project_id else None,
        "repo_analysis_id": str(use.repo_analysis_id) if use.repo_analysis_id else None,
        "capability_class": use.capability_class,
        "autonomy_level": use.autonomy_level,
        "status": use.status,
        "created_at": use.created_at,
        "updated_at": use.updated_at,
    }


def _full(db: Session, use: AiUse) -> dict:
    decisions = _decisions(db, use.id)
    return {
        **_base(use),
        "scores": use.scores,
        "guardrails": use.guardrails,
        "override_controls": use.override_controls,
        "guardrails_in_place": sum(1 for g in ref.GUARDRAIL_IDS if use.guardrails.get(g)),
        "guardrails_total": len(ref.GUARDRAIL_IDS),
        "overrides_in_place": sum(1 for g in ref.OVERRIDE_IDS if use.override_controls.get(g)),
        "overrides_total": len(ref.OVERRIDE_IDS),
        "assessment": assess(use.scores),
        "decision_count": len(decisions),
        "latest_decision": _decision(decisions[0]) if decisions else None,
    }


def _row(use: AiUse, latest: AiUseDecision | None, count: int) -> dict:
    result = assess(use.scores)
    return {
        **_base(use),
        "tier": result["tier"],
        "tier_name": result["tier_name"],
        "total": result["total"],
        "scored_count": result["scored_count"],
        "weak_evidence_count": result["weak_evidence_count"],
        "decision_count": count,
        "latest_outcome": latest.outcome if latest else None,
        "review_by": latest.review_by if latest else None,
    }


def _latest_by_use(db: Session) -> tuple[dict[uuid.UUID, AiUseDecision], Counter]:
    latest: dict[uuid.UUID, AiUseDecision] = {}
    counts: Counter = Counter()
    for d in db.scalars(
        select(AiUseDecision).order_by(AiUseDecision.created_at.desc(), AiUseDecision.id)
    ):
        counts[d.ai_use_id] += 1
        latest.setdefault(d.ai_use_id, d)
    return latest, counts


# ---------------------------------------------------------------- reference, starters, summary
@router.get("/reference")
def get_reference():
    return ref.reference()


@router.post("/uses/starters")
def get_starters():
    """Draft templates for this workspace's own AI features. Nothing is saved."""
    return {"starters": starters(), "saves_nothing": True}


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    uses = list(db.scalars(select(AiUse).order_by(AiUse.name)))
    latest, _ = _latest_by_use(db)
    today = date.today()
    by_tier = {t: 0 for t in (*[b["tier"] for b in ref.BANDS], INCOMPLETE)}
    by_outcome = {o: 0 for o in ref.OUTCOMES}
    overdue, without, weak_uses, weak_total = [], [], 0, 0
    for use in uses:
        by_tier[use.tier if use.tier in by_tier else INCOMPLETE] += 1
        d = latest.get(use.id)
        if d is None:
            without.append({"id": str(use.id), "name": use.name})
        else:
            by_outcome[d.outcome] += 1
            if d.review_by is not None and d.review_by < today:
                overdue.append(
                    {
                        "id": str(use.id),
                        "name": use.name,
                        "outcome": d.outcome,
                        "review_by": d.review_by,
                        "days_overdue": (today - d.review_by).days,
                    }
                )
        weak = assess(use.scores)["weak_evidence_count"]
        weak_total += weak
        weak_uses += 1 if weak else 0
    return {
        "total_uses": len(uses),
        "by_tier": by_tier,
        "by_outcome": by_outcome,
        "by_outcome_note": "Counts each AI use once, by its latest decision.",
        "overdue_reviews": overdue,
        "uses_without_decision": without,
        "weak_evidence": {"uses_affected": weak_uses, "scores_affected": weak_total},
        "as_of": today,
    }


# ---------------------------------------------------------------- uses
@router.get("/uses")
def list_uses(db: Session = Depends(get_db)):
    latest, counts = _latest_by_use(db)
    rows = db.scalars(select(AiUse).order_by(AiUse.updated_at.desc()))
    return [_row(u, latest.get(u.id), counts[u.id]) for u in rows]


@router.post("/uses", status_code=201)
def create_use(body: UseIn, db: Session = Depends(get_db)):
    _links(db, body.project_id, body.repo_analysis_id)
    use = AiUse(
        name=_name(db, body.name),
        description=_text(db, body.description, MAX_DESCRIPTION),
        kind=_one_of("kind", body.kind, ref.KINDS),
        project_id=body.project_id,
        repo_analysis_id=body.repo_analysis_id,
        capability_class=_one_of(
            "capability_class", body.capability_class, ref.CAPABILITY_CLASSES, nullable=True
        ),
        autonomy_level=body.autonomy_level,
        scores=_scores(db, body.scores),
        guardrails=_flags("guardrails", body.guardrails, ref.GUARDRAIL_IDS),
        override_controls=_flags("override_controls", body.override_controls, ref.OVERRIDE_IDS),
    )
    _recompute(use)
    db.add(use)
    db.commit()
    db.refresh(use)
    return _full(db, use)


@router.get("/uses/{use_id}")
def get_use(use_id: uuid.UUID, db: Session = Depends(get_db)):
    return _full(db, _get(db, use_id))


@router.patch("/uses/{use_id}")
def update_use(use_id: uuid.UUID, body: UsePatch, db: Session = Depends(get_db)):
    use = _get(db, use_id)
    fields = body.model_fields_set
    if "name" in fields:
        use.name = _name(db, body.name or "")
    if "description" in fields:
        use.description = _text(db, body.description or "", MAX_DESCRIPTION)
    if "kind" in fields:
        use.kind = _one_of("kind", body.kind, ref.KINDS)
    if "project_id" in fields or "repo_analysis_id" in fields:
        project_id = body.project_id if "project_id" in fields else use.project_id
        analysis_id = (
            body.repo_analysis_id if "repo_analysis_id" in fields else use.repo_analysis_id
        )
        _links(db, project_id, analysis_id)
        use.project_id, use.repo_analysis_id = project_id, analysis_id
    if "capability_class" in fields:
        use.capability_class = _one_of(
            "capability_class", body.capability_class, ref.CAPABILITY_CLASSES, nullable=True
        )
    if "autonomy_level" in fields:
        use.autonomy_level = body.autonomy_level
    if "scores" in fields:
        use.scores = _scores(db, body.scores or {})
    if "guardrails" in fields:
        use.guardrails = _flags("guardrails", body.guardrails or {}, ref.GUARDRAIL_IDS)
    if "override_controls" in fields:
        use.override_controls = _flags(
            "override_controls", body.override_controls or {}, ref.OVERRIDE_IDS
        )
    _recompute(use)
    db.commit()
    db.refresh(use)
    return _full(db, use)


@router.delete("/uses/{use_id}", status_code=204)
def delete_use(use_id: uuid.UUID, confirm: bool = False, db: Session = Depends(get_db)):
    use = _get(db, use_id)
    if not confirm:
        raise bad_request(
            "Deleting an AI use permanently removes its decision history too. Confirm to continue.",
            code="confirmation_required",
        )
    db.delete(use)
    db.commit()
    return Response(status_code=204)


# ---------------------------------------------------------------- decisions (append-only)
@router.post("/uses/{use_id}/decisions", status_code=201)
def add_decision(use_id: uuid.UUID, body: DecisionIn, db: Session = Depends(get_db)):
    use = _get(db, use_id)
    outcome = _one_of("outcome", body.outcome, tuple(ref.OUTCOMES))
    reason = _text(db, body.reason, MAX_DECISION_TEXT)
    if not reason:
        raise _invalid("reason", "Give the reason for the decision.")
    conditions = _text(db, body.conditions, MAX_DECISION_TEXT)
    if outcome in ref.CONDITION_OUTCOMES and not conditions:
        raise _invalid("conditions", "State the conditions for this outcome.")
    decided_by = _text(db, body.decided_by, MAX_DECIDED_BY) or "owner"
    decided_on = body.decided_on or date.today()
    if body.review_by is not None and body.review_by <= decided_on:
        raise _invalid("review_by", "The review date must be after the decision date.")
    if use.tier == INCOMPLETE and outcome not in ref.INCOMPLETE_OK_OUTCOMES:
        raise AppError(
            409,
            "use_incomplete",
            "Score all ten dimensions before this decision. Only 'pilot' or 'stop' can be "
            "recorded on an AI use that is not fully scored.",
        )
    decision = AiUseDecision(
        ai_use_id=use.id,
        outcome=outcome,
        conditions=conditions,
        reason=reason,
        decided_by=decided_by,
        decided_on=decided_on,
        review_by=body.review_by,
        snapshot=_snapshot(use),
    )
    db.add(decision)
    db.commit()
    db.refresh(decision)
    return _decision(decision)


@router.get("/uses/{use_id}/decisions")
def list_decisions(use_id: uuid.UUID, db: Session = Depends(get_db)):
    _get(db, use_id)
    return [_decision(d) for d in _decisions(db, use_id)]


# ---------------------------------------------------------------- repository review evidence
def _review_row(db: Session, use: AiUse) -> RepoAnalysis:
    if use.repo_analysis_id is None:
        raise conflict(
            "This AI use is not linked to a repository analysis. Link one first.",
            "no_repository_link",
        )
    row = db.get(RepoAnalysis, use.repo_analysis_id)
    if row is None or row.review_status != "ready" or not row.review:
        raise conflict(
            "The linked repository analysis has no stored review yet.", "review_not_ready"
        )
    return row


@router.get("/uses/{use_id}/review-evidence")
def review_evidence(use_id: uuid.UUID, db: Session = Depends(get_db)):
    """Suggested evidence text from the linked repository review. Suggests, never scores;
    nothing is written."""
    use = _get(db, use_id)
    return evidence.build(_review_row(db, use), use)


@router.post("/uses/{use_id}/review-evidence/apply")
def apply_review_evidence(use_id: uuid.UUID, body: EvidenceApplyIn, db: Session = Depends(get_db)):
    """Append the chosen evidence to each dimension's reason. Scores are never changed; the label
    becomes 'verified_fact' only where it was 'unresolved'."""
    use = _get(db, use_id)
    built = evidence.build(_review_row(db, use), use)
    by_id = {s["id"]: s for s in built["suggestions"]}
    unknown = [i for i in body.suggestion_ids if i not in by_id]
    if unknown:
        raise _invalid("suggestion_ids", f"Unknown suggestion id(s): {', '.join(unknown)[:200]}.")
    stamp = f"From repository review, {built['review_date'].isoformat()}"
    scores = {k: dict(v) for k, v in use.scores.items()}
    applied, skipped = [], []
    for sid in dict.fromkeys(body.suggestion_ids):
        s = by_id[sid]
        entry = scores.get(s["dimension"])
        if entry is None:
            skipped.append({"id": sid, "reason": "dimension_not_scored"})
            continue
        addition = f"{stamp}: {s['evidence_text']}"
        existing = entry.get("reason", "")
        if f"{stamp}: {s['evidence_text'][:40]}" in existing:
            skipped.append({"id": sid, "reason": "already_applied"})
            continue
        combined = f"{existing}\n\n{addition}" if existing.strip() else addition
        truncated = len(combined) > MAX_REASON
        if truncated:
            room = MAX_REASON - len(existing) - 2 if existing.strip() else MAX_REASON
            if room < 40:
                skipped.append({"id": sid, "reason": "no_room_in_reason"})
                continue
            combined = combined[: MAX_REASON - 1] + "…"
        entry["reason"] = combined
        if entry.get("label", "unresolved") == "unresolved":
            entry["label"] = "verified_fact"
        scores[s["dimension"]] = entry
        applied.append({"id": sid, "dimension": s["dimension"], "truncated": truncated})
    use.scores = scores
    _recompute(use)
    db.commit()
    db.refresh(use)
    return {"applied": applied, "skipped": skipped, "use": _full(db, use)}


# ---------------------------------------------------------------- Word and other exports
Format = Literal["docx", "pdf", "pptx", "md"]
MIME = {**exports.MIME, "md": "text/markdown; charset=utf-8"}
DOWNLOAD_HEADERS = {"X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}


def _download(db: Session, fmt: str, title: str, subtitle: str, md: str) -> Response:
    title, md = privacy.clean(db, title) or "", privacy.clean(db, md) or ""
    try:
        content = md.encode() if fmt == "md" else exports.render(fmt, title, md, subtitle)
    except Exception as e:  # noqa: BLE001 - a document failure must not leak details
        raise AppError(500, "export_failed", "The document could not be generated.") from e
    name = exports.filename(title, fmt)
    return Response(
        content,
        media_type=MIME[fmt],
        headers={"Content-Disposition": f'attachment; filename="{name}"', **DOWNLOAD_HEADERS},
    )


@router.get("/export")
def export_register(format: Format = Query(default="docx"), db: Session = Depends(get_db)):
    """The register as a document: counts, a table of every AI use and overdue reviews."""
    uses = list(db.scalars(select(AiUse).order_by(AiUse.name)))
    latest, _ = _latest_by_use(db)
    title, sub, md = documents.register_document(
        summary(db), [(u, assess(u.scores)) for u in uses], latest, date.today()
    )
    return _download(db, format, title, sub, md)


@router.get("/uses/{use_id}/export")
def export_use(
    use_id: uuid.UUID, format: Format = Query(default="docx"), db: Session = Depends(get_db)
):
    """One AI use assessment as a document."""
    use = _get(db, use_id)
    title, sub, md = documents.use_document(
        use, assess(use.scores), _decisions(db, use.id), date.today()
    )
    return _download(db, format, title, sub, md)
