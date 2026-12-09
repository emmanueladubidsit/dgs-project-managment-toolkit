# ruff: noqa: E501
"""Saved analyses, waivers and comparison (ADR 0023, slice 3). A run is kept so the next one can be
compared with it; a finding the owner accepts is waived with a reason and stays waived across runs
(keyed by folder identity and the stable finding key). A defect cannot be waived (none exists yet, but the
rule is the same as ADR 0019). The folder path is never stored: only a SHA-256 of it."""

import copy
import hashlib
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError, not_found
from app.models.system_design import DesignAnalysis, DesignFindingWaiver
from app.services.repo_analyzer.review import verdict as V
from app.services.repo_analyzer.waivers import DEFAULT_OWNER, MAX_REASON, MIN_REASON

KEEP_PER_FOLDER = 20
__all__ = ["MAX_REASON", "get", "identity", "listing", "save", "state", "unwaive", "waive"]


def identity(root: Path) -> str:
    return "local:" + hashlib.sha256(str(root).encode()).hexdigest()[:40]


def save(
    db: Session, kind: str, label: str, root: Path, constraints: dict, report: dict
) -> DesignAnalysis:
    ident = identity(root)
    row = DesignAnalysis(
        source_kind=kind,
        source_label=label[:200],
        identity=ident,
        constraints=constraints,
        report=report,
    )
    db.add(row)
    db.flush()
    old = db.scalars(
        select(DesignAnalysis)
        .where(DesignAnalysis.identity == ident)
        .order_by(DesignAnalysis.created_at.desc())
        .offset(KEEP_PER_FOLDER)
    ).all()
    for o in old:
        db.delete(o)
    db.commit()
    db.refresh(row)
    return row


def get(db: Session, analysis_id) -> DesignAnalysis:
    row = db.get(DesignAnalysis, analysis_id)
    if row is None:
        raise not_found("System design analysis")
    return row


def _waivers(db: Session, ident: str) -> dict[str, DesignFindingWaiver]:
    rows = db.scalars(
        select(DesignFindingWaiver).where(DesignFindingWaiver.identity == ident)
    ).all()
    return {w.finding_key: w for w in rows}


def previous(db: Session, row: DesignAnalysis) -> DesignAnalysis | None:
    return db.scalars(
        select(DesignAnalysis)
        .where(
            DesignAnalysis.identity == row.identity,
            DesignAnalysis.id != row.id,
            DesignAnalysis.created_at < row.created_at,
        )
        .order_by(DesignAnalysis.created_at.desc())
        .limit(1)
    ).first()


def _public(w: DesignFindingWaiver) -> dict:
    return {"reason": w.reason, "owner": w.owner, "waived_on": w.waived_on.isoformat()}


def state(db: Session, row: DesignAnalysis) -> dict:
    """The stored report with waivers applied, the verdict recomputed and the comparison with the run before."""
    report = copy.deepcopy(row.report)
    waivers = _waivers(db, row.identity)
    findings = report["findings"]
    waived = {f["key"] for f in findings if f["key"] in waivers and V.waivable(f)}
    by_key = {k: _public(waivers[k]) for k in waived}
    for f in findings:
        f["waiver"] = by_key.get(f["key"])
    for item in report["checklist"]:
        for f in item["findings"]:
            f["waiver"] = by_key.get(f["key"])
    prev = previous(db, row)
    comparison = None
    if prev is not None:
        comparison = {
            "previous_id": str(prev.id),
            "previous_analysed_at": prev.created_at.isoformat(timespec="seconds"),
            **V.compare(findings, prev.report["findings"], waived),
        }
    report["verdict"] = V.verdict(findings, waived)
    report["comparison"] = comparison
    report["id"] = str(row.id)
    report["source"] = {
        "kind": row.source_kind,
        "id": report.get("source", {}).get("id"),
        "label": row.source_label,
    }
    report["analysed_at"] = row.created_at.isoformat(timespec="seconds")
    return report


def listing(db: Session, limit: int = 30) -> list[dict]:
    rows = db.scalars(
        select(DesignAnalysis).order_by(DesignAnalysis.created_at.desc()).limit(limit)
    ).all()
    out = []
    for r in rows:
        waivers = _waivers(db, r.identity)
        findings = r.report.get("findings", [])
        waived = {f["key"] for f in findings if f["key"] in waivers and V.waivable(f)}
        out.append({
            "id": str(r.id), "label": r.source_label, "kind": r.source_kind, "analysed_at": r.created_at.isoformat(timespec="seconds"),
            "verdict": V.verdict(findings, waived)["verdict"], "findings": len(findings), "waived": len(waived),
        })  # fmt: skip
    return out


def _validate(reason: str, owner: str | None) -> tuple[str, str]:
    reason = " ".join((reason or "").split())
    if len(reason) < MIN_REASON:
        raise AppError(
            422, "validation_error", f"Give a reason of at least {MIN_REASON} characters.",
            [{"field": "reason", "message": f"At least {MIN_REASON} characters."}],
        )  # fmt: skip
    return reason, (owner or "").strip()[:100] or DEFAULT_OWNER


def waive(
    db: Session, row: DesignAnalysis, key: str, reason: str, owner: str | None
) -> DesignFindingWaiver:
    reason, owner = _validate(reason, owner)
    finding = next((f for f in row.report["findings"] if f["key"] == key), None)
    if finding is None:
        raise not_found("Finding")
    if not V.waivable(finding):
        raise AppError(
            409,
            "defect_not_waivable",
            "A defect cannot be waived. Fix it, or change the rule if it is wrong.",
        )
    existing = _waivers(db, row.identity).get(key)
    if existing is None:
        existing = DesignFindingWaiver(
            identity=row.identity,
            finding_key=key,
            rule_id=finding["rule_id"],
            reason=reason,
            owner=owner,
            waived_on=date.today(),
        )
        db.add(existing)
    else:
        existing.reason, existing.owner, existing.waived_on = reason, owner, date.today()
    db.commit()
    db.refresh(existing)
    return existing


def unwaive(db: Session, row: DesignAnalysis, key: str) -> None:
    existing = _waivers(db, row.identity).get(key)
    if existing is None:
        raise not_found("Waiver")
    db.delete(existing)
    db.commit()
