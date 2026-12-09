# ruff: noqa: E501  (prose strings and patterns are one per line)
"""System design analysis (ADR 0023), slice 1: an architecture model inferred from a prepared folder, a
checklist, findings and a verdict. Pure functions: nothing is executed, there is no network and no AI call.
There is no overall score."""

from datetime import datetime
from pathlib import Path

from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.review import verdict
from app.services.system_design import checklist, detect, diagram, tradeoffs
from app.services.system_design.rules import classify

ANALYSIS_VERSION = 1
CONSTRAINT_KEYS = ("users", "requests_per_second", "availability_target_percent", "data_gb")
LIMITATIONS = (
    "Static analysis only: nothing was run. The model shows what the repository states, not how the system behaves under load.",
    "Scale, traffic, hosting, load balancing outside the repository and CDN use cannot be seen in code. Those items say "
    "'not determinable' and name what you would have to state; no figure is guessed.",
    "Detection is by dependency names, configuration and line patterns, so findings marked 'approximate' need a person to confirm them.",
    "Only source and configuration files up to 200 KB are read, at most 1,500 of them; nothing read is stored except paths and line numbers.",
    "No rule here has been measured against a labelled corpus yet, so none can fail a review; the two policy rules ask for your decision.",
    "No overall score or grade is given.",
)


def clean_constraints(raw: dict | None) -> dict:
    """Only the known, positive numeric keys; anything else is dropped."""
    out: dict = {}
    for key in CONSTRAINT_KEYS:
        value = (raw or {}).get(key)
        if isinstance(value, bool) or not isinstance(value, int | float) or value <= 0:
            continue
        if key == "availability_target_percent" and value >= 100:
            continue
        out[key] = value
    return out


def analyse(
    root: Path,
    facts: dict,
    constraints: dict | None = None,
    *,
    max_files: int = 20_000,
    max_bytes: int = 200 * 1024 * 1024,
) -> dict:
    """The design analysis of a prepared folder. `facts` are the repository facts (ADR 0013)."""
    owner = clean_constraints(constraints)
    files = facts_mod.walk(root, max_files, max_bytes)["files"]
    model = detect.build(root, facts, files)
    items = checklist.run(model, owner)
    findings = [f for it in items for f in it["findings"]]
    order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    findings.sort(
        key=lambda f: (
            order[f["severity"]],
            f["rule_id"],
            f["evidence"][0]["path"] if f["evidence"] else "",
        )
    )
    seen: dict[str, int] = {}
    for n, f in enumerate(findings, start=1):
        f["id"] = f"D-{n:03d}"
        f["effect"], f["tier"] = classify(f["rule_id"])
        seen[f["key"]] = seen.get(f["key"], 0) + 1
        if seen[f["key"]] > 1:
            f["key"] = f"{f['key']}-{seen[f['key']]}"
    status_counts = {
        s: sum(1 for i in items if i["status"] == s)
        for s in (checklist.PRESENT, checklist.PARTIAL, checklist.MISSING, checklist.UNKNOWN)
    }
    limitations = list(LIMITATIONS)
    if model.truncated:
        limitations.append(
            "More than 1,500 files qualified, so only the first 1,500 (configuration first) were read."
        )
    return {
        "version": ANALYSIS_VERSION,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "model": {
            "elements": model.elements,
            "route_count": model.counts.get("route", 0),
            "files_read": model.scanned,
        },
        "checklist": items,
        "findings": findings,
        "trade_offs": tradeoffs.build(model),
        "diagram": diagram.build(model),
        "verdict": verdict.verdict(findings),
        "summary": {"by_status": status_counts, "findings": len(findings)},
        "constraints": owner,
        "availability": checklist.availability_note(owner, items),
        "limitations": limitations,
    }
