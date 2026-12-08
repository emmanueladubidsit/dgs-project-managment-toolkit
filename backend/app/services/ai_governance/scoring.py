"""Criticality scoring: ten dimensions scored 1..5, a total, a tier and an explanation.

A tier is only given when all ten are scored; otherwise it is 'incomplete' and no tier is guessed.
Weak evidence (label 'unresolved' or no reason) is counted and reported, never hidden."""

from app.services.ai_governance.reference import (
    BANDS,
    DIMENSION_IDS,
    DIMENSION_NAMES,
    DIMENSIONS,
    EVIDENCE_LABELS,
    TIER_CONTROLS,
)

INCOMPLETE = "incomplete"


def tier_for(total: int) -> str:
    for band in BANDS:
        if band["min"] <= total <= band["max"]:
            return band["tier"]
    raise ValueError(f"A total of {total} is outside 10 to 50.")


def is_weak(entry: dict) -> bool:
    return (
        entry.get("label", "unresolved") == "unresolved" or not str(entry.get("reason", "")).strip()
    )


def assess(scores: dict) -> dict:
    """scores: {dimension id: {score, label, reason}} (missing = unscored)."""
    scored = [d for d in DIMENSIONS if d["id"] in scores]
    missing = [d["id"] for d in DIMENSIONS if d["id"] not in scores]
    total = sum(scores[d["id"]]["score"] for d in scored)
    complete = not missing
    tier = tier_for(total) if complete else INCOMPLETE
    weak = [d["id"] for d in scored if is_weak(scores[d["id"]])]
    rows = [
        {
            "id": d["id"],
            "name": d["name"],
            "score": scores[d["id"]]["score"],
            "label": scores[d["id"]].get("label", "unresolved"),
            "label_name": EVIDENCE_LABELS.get(scores[d["id"]].get("label", "unresolved")),
            "reason": scores[d["id"]].get("reason", ""),
            "weak_evidence": d["id"] in weak,
            "guide": d["guide"][scores[d["id"]]["score"]],
            "share_of_total": round(scores[d["id"]]["score"] / total, 3) if total else 0,
        }
        for d in scored
    ]
    ranked = sorted(rows, key=lambda r: (-r["score"], DIMENSION_IDS.index(r["id"])))
    drivers = [r for r in ranked if r["score"] >= 4] or ranked[:3]
    return {
        "total": total if complete else None,
        "partial_total": total,
        "tier": tier,
        "tier_name": TIER_CONTROLS[tier]["name"],
        "complete": complete,
        "scored_count": len(scored),
        "dimension_count": len(DIMENSIONS),
        "missing": missing,
        "missing_names": [DIMENSION_NAMES[m] for m in missing],
        "weak_evidence_count": len(weak),
        "weak_evidence": weak,
        "explanation": {
            "contributions": rows,
            "drivers": [{"id": r["id"], "name": r["name"], "score": r["score"]} for r in drivers],
            "summary": _summary(tier, total, complete, drivers, missing),
        },
        "required_controls": TIER_CONTROLS[tier]["controls"],
    }


def _summary(tier: str, total: int, complete: bool, drivers: list[dict], missing: list[str]) -> str:
    if not complete:
        return (
            f"{len(DIMENSION_IDS) - len(missing)} of {len(DIMENSION_IDS)} dimensions scored; "
            "no tier is given until all ten are scored."
        )
    names = ", ".join(f"{d['name']} ({d['score']})" for d in drivers)
    return f"Total {total} of 50, tier {TIER_CONTROLS[tier]['name']}. Highest scores: {names}."
