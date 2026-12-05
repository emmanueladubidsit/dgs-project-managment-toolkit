"""Verdict, waiver state and re-review comparison (ADR 0019 A). Pure functions over findings.

There is still no score. The verdict is derived from the open findings by rule:
  FAIL             any open gating defect (a defect cannot be waived, so it stays open)
  REVIEW_REQUIRED  any open policy finding or provisional defect
  PASS             otherwise
Advisory findings (signals, advice) never drive the verdict. A gating defect whose confidence is
'approximate' (a pattern match no parse confirmed) is treated as provisional, so an unconfirmed
text match asks for a review instead of failing outright."""

from app.services.repo_analyzer.review.model import finding_key
from app.services.repo_analyzer.review.rules import classify

VERDICTS = ("FAIL", "REVIEW_REQUIRED", "PASS")
MAX_REASONS = 20


def annotate(findings: list[dict]) -> list[dict]:
    """Set effect, tier and a unique stable key on every finding, in place. Idempotent, so it also
    classifies reviews stored before ADR 0019. Findings of one rule on the same path are told
    apart by order (`-2`, `-3`)."""
    seen: dict[str, int] = {}
    for f in findings:
        f["effect"], f["tier"] = classify(f["rule_id"])
        base = finding_key(f["rule_id"], [e["path"] for e in f.get("evidence", [])])
        seen[base] = seen.get(base, 0) + 1
        f["key"] = base if seen[base] == 1 else f"{base}-{seen[base]}"
    return findings


def waivable(f: dict) -> bool:
    return f["effect"] != "defect"


def _driver(f: dict) -> str | None:
    """'FAIL' or 'REVIEW_REQUIRED' when this open finding drives the verdict, else None."""
    if f["effect"] == "defect":
        if f["tier"] == "gating" and f.get("confidence") == "confirmed":
            return "FAIL"
        if f["tier"] in ("gating", "provisional"):
            return "REVIEW_REQUIRED"
    if f["effect"] == "policy" and f["tier"] != "advisory":
        return "REVIEW_REQUIRED"
    return None


def verdict(findings: list[dict], waived_keys: set[str] | frozenset[str] = frozenset()) -> dict:
    """{verdict, reasons: [{rule_id, id, key, drives, effect, tier, title}], counts}. Waived
    findings are excluded. Reasons list the rules that drove the verdict (highest first)."""
    reasons = []
    for f in findings:
        drives = _driver(f)
        if drives and f["key"] not in waived_keys:
            reasons.append({
                "rule_id": f["rule_id"], "id": f["id"], "key": f["key"], "drives": drives,
                "effect": f["effect"], "tier": f["tier"], "title": f["title"],
            })  # fmt: skip
    if any(r["drives"] == "FAIL" for r in reasons):
        result = "FAIL"
    elif reasons:
        result = "REVIEW_REQUIRED"
    else:
        result = "PASS"
    reasons.sort(key=lambda r: (r["drives"] != "FAIL", r["rule_id"], r["id"]))
    return {
        "verdict": result,
        "reasons": [r for r in reasons if r["drives"] == result][:MAX_REASONS],
        "open_driving": len(reasons),
        "waived": sum(1 for f in findings if f["key"] in waived_keys),
    }


def _brief(f: dict) -> dict:
    return {k: f[k] for k in ("key", "id", "rule_id", "severity", "title", "effect", "tier")}


def compare(current: list[dict], previous: list[dict], waived_keys: set[str]) -> dict:
    """Current against the previous review of the same repository, by stable key."""
    before = {f["key"]: f for f in previous}
    now = {f["key"]: f for f in current}
    return {
        "new": [_brief(f) for k, f in now.items() if k not in before and k not in waived_keys],
        "fixed": [_brief(f) for k, f in before.items() if k not in now],
        "still_open": [_brief(f) for k, f in now.items() if k in before and k not in waived_keys],
        "waived": [_brief(f) for k, f in now.items() if k in waived_keys],
    }
