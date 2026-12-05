"""Review state for one analysis (ADR 0019 A): waivers, the verdict and the comparison with the
previous review of the same repository. Waivers hang off the repository identity and the stable
finding key, so they survive a re-review. A defect can never be waived."""

import hashlib
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError, not_found
from app.models.repo_analysis import RepoAnalysis, RepoFindingWaiver
from app.services.repo_analyzer.review import verdict as V

MIN_REASON = 10
MAX_REASON = 1000
DEFAULT_OWNER = "owner"


def identity(row: RepoAnalysis) -> str:
    """GitHub: the canonical URL. Local: a hash of the folder path (the path is never stored)."""
    if row.source_kind == "local":
        digest = hashlib.sha256((row.local_path or row.url).encode()).hexdigest()
        return f"local:{digest[:40]}"
    return row.url.lower()


def _waivers(db: Session, row: RepoAnalysis) -> dict[str, RepoFindingWaiver]:
    rows = db.scalars(
        select(RepoFindingWaiver).where(
            RepoFindingWaiver.source_kind == row.source_kind,
            RepoFindingWaiver.repo_identity == identity(row),
        )
    ).all()
    return {w.finding_key: w for w in rows}


def previous_review(db: Session, row: RepoAnalysis) -> RepoAnalysis | None:
    """The most recent earlier finished analysis of the same repository with a ready review."""
    same = (
        RepoAnalysis.local_path == row.local_path
        if row.source_kind == "local"
        else func.lower(RepoAnalysis.url) == row.url.lower()
    )
    return db.scalars(
        select(RepoAnalysis)
        .where(
            RepoAnalysis.source_kind == row.source_kind,
            same,
            RepoAnalysis.id != row.id,
            RepoAnalysis.created_at < row.created_at,
            RepoAnalysis.status == "done",
            RepoAnalysis.review_status == "ready",
        )
        .order_by(RepoAnalysis.created_at.desc())
        .limit(1)
    ).first()


def _public(w: RepoFindingWaiver) -> dict:
    return {"reason": w.reason, "owner": w.owner, "waived_on": w.waived_on.isoformat()}


def state(db: Session, row: RepoAnalysis) -> dict | None:
    """{findings, verdict, comparison} for a ready review, else None. Findings are copies with
    effect, tier, key and `waiver` (null or the owner's reason) filled in."""
    if row.review_status != "ready" or not row.review:
        return None
    findings = V.annotate([dict(f) for f in row.review.get("findings", [])])
    waivers = _waivers(db, row)
    waived = {f["key"] for f in findings if f["key"] in waivers and V.waivable(f)}
    for f in findings:
        f["waiver"] = _public(waivers[f["key"]]) if f["key"] in waived else None
    prev = previous_review(db, row)
    comparison = None
    if prev is not None:
        before = V.annotate([dict(f) for f in prev.review.get("findings", [])])
        comparison = {
            "previous_id": str(prev.id),
            "previous_reviewed_at": prev.created_at.isoformat(timespec="seconds"),
            **V.compare(findings, before, waived),
        }
    return {"findings": findings, "verdict": V.verdict(findings, waived), "comparison": comparison}


def _validate(reason: str, owner: str | None) -> tuple[str, str]:
    reason = " ".join((reason or "").split())
    if len(reason) < MIN_REASON:
        raise AppError(
            422, "validation_error", f"Give a reason of at least {MIN_REASON} characters.",
            [{"field": "reason", "message": f"At least {MIN_REASON} characters."}],
        )  # fmt: skip
    return reason, (owner or "").strip() or DEFAULT_OWNER


def waive(
    db: Session, row: RepoAnalysis, key: str, reason: str, owner: str | None
) -> RepoFindingWaiver:
    reason, owner = _validate(reason, owner)
    finding = next(
        (f for f in V.annotate([dict(f) for f in (row.review or {}).get("findings", [])])
         if f["key"] == key),
        None,
    )  # fmt: skip
    if finding is None:
        raise not_found("Finding")
    if not V.waivable(finding):
        raise AppError(
            409, "defect_not_waivable",
            "A defect cannot be waived. Fix it, or change the rule if it is wrong.",
        )  # fmt: skip
    existing = _waivers(db, row).get(key)
    if existing is None:
        existing = RepoFindingWaiver(
            source_kind=row.source_kind, repo_identity=identity(row), finding_key=key,
            rule_id=finding["rule_id"], reason=reason, owner=owner, waived_on=date.today(),
        )  # fmt: skip
        db.add(existing)
    else:
        existing.reason, existing.owner, existing.waived_on = reason, owner, date.today()
    db.commit()
    db.refresh(existing)
    return existing


def unwaive(db: Session, row: RepoAnalysis, key: str) -> None:
    existing = _waivers(db, row).get(key)
    if existing is None:
        raise not_found("Waiver")
    db.delete(existing)
    db.commit()


__all__ = ["identity", "previous_review", "state", "waive", "unwaive"]
