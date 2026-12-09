# ruff: noqa: E501
"""Re-review and plan progress (ADR 0020, slice 3). Reading only: it re-runs the existing review, compares it
with `review-baseline.json` in the adopted folder (new / fixed / still open, by rule and path), and reads each
step of `adoption-plan.md` against what the review recommends now. Nothing is written, run or assumed: a step
is "resolved" only because the review no longer recommends it, and the page says that is what it means."""

import json
import os
import re
import stat
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from app.errors import AppError
from app.services.standards_adoption import apply as apply_svc
from app.services.standards_adoption import preview as pv
from app.services.standards_adoption import recommendations as R
from app.services.standards_adoption import source as source_svc
from app.services.standards_adoption import stack as stack_mod

MAX_FILE_BYTES = 400_000
MAX_ROWS_SHOWN = 40
STEP = re.compile(r"^### Step (\d+): (.+?)(?: \(owner action\))?\s*$", re.M | re.I)
STATIC_TITLES = {
    "Add a test baseline": "std.tests_baseline",
    "Add tests for source files without one": "std.test_naming",
    "Add an .editorconfig": "std.editorconfig",
    "Add a .gitignore": "std.gitignore",
    "Add continuous integration": "std.ci",
    "Write or extend the README": "std.readme",
    "Add a contribution guide": "std.contributing",
    "Take secret-looking files out of the project": "std.remove_committed_secret_files",
    "Rotate secrets that look exposed": "std.rotate_exposed_secrets",
    "Pin dependencies": "std.pin_dependencies",
    "Choose a licence": "std.add_licence",
    "Fix the AI-agent setup problems": "std.fix_agent_setup",
    "Break import cycles": "std.break_import_cycles",
    "Split very long or very complex functions": "std.split_long_functions",
    "Split very large files and classes": "std.split_large_files",
    "Move to the standard layout for this stack": "std.standard_layout",
}  # fmt: skip


def step_id(title: str) -> str | None:
    """The recommendation a plan step came from, or None for the fixed first and last steps."""
    if title in STATIC_TITLES:
        return STATIC_TITLES[title]
    if title.startswith("Add ") and title.endswith(" with one command each"):
        return "std.lint_format"
    return None


def _read(path: Path) -> bytes | None:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        data = os.read(fd, MAX_FILE_BYTES + 1)
    finally:
        os.close(fd)
    return data if len(data) <= MAX_FILE_BYTES else None


def _baseline(target: Path) -> dict:
    raw = _read(target / "review-baseline.json")
    try:
        doc = json.loads(raw) if raw else None
        rows = doc["rows"]
        assert isinstance(rows, list)
    except (ValueError, KeyError, TypeError, AssertionError) as e:
        raise AppError(
            422,
            "baseline_invalid",
            "review-baseline.json is missing or not valid, so there is nothing to compare with.",
        ) from e
    clean = []
    for r in rows:
        if isinstance(r, dict) and isinstance(r.get("rule_id"), str):
            path = r.get("path") if isinstance(r.get("path"), str) else None
            clean.append((r["rule_id"], path.lower() if path else None, r.get("severity")))
    return {
        "rows": clean,
        "truncated": bool(doc.get("rows_truncated")),
        "generated_at": doc.get("review_generated_at"),
    }


def _current(findings: list[dict], skip: str = "") -> set[tuple[str, str | None]]:
    """(rule, path) pairs of the findings, leaving out anything inside the adopted folder `skip`: the kit's own
    script and documents are not part of the project being measured."""
    out: set[tuple[str, str | None]] = set()
    for f in findings:
        paths = [e.get("path") for e in (f.get("evidence") or [])] or [None]
        for p in paths:
            if p and skip and str(p).lower().startswith(skip.lower() + "/"):
                continue
            out.add((f["rule_id"], str(p).lower()[: pv.TPL.BASELINE_PATH_MAX] if p else None))
    return out


def _row(rule: str, path: str | None) -> dict:
    return {"rule_id": rule, "path": path}


def compare(baseline: dict, findings: list[dict], skip: str = "") -> dict:
    before = {(r, p) for r, p, _ in baseline["rows"]}
    now = _current(findings, skip)
    parts = {
        "fixed": sorted(before - now, key=lambda x: (x[0], x[1] or "")),
        "still_open": sorted(before & now, key=lambda x: (x[0], x[1] or "")),
        "new": sorted(now - before, key=lambda x: (x[0], x[1] or "")),
    }
    return {
        "counts": {k: len(v) for k, v in parts.items()},
        **{k: [_row(*x) for x in v[:MAX_ROWS_SHOWN]] for k, v in parts.items()},
        "shown_limit": MAX_ROWS_SHOWN,
        "baseline_truncated": baseline["truncated"],
        "baseline_generated_at": baseline["generated_at"],
    }


def plan_progress(target: Path, now_ids: set[str]) -> list[dict]:
    raw = _read(target / "adoption-plan.md")
    if raw is None:
        return []
    text = raw.decode("utf-8", "replace")
    steps = []
    for number, title in STEP.findall(text):
        title = title.strip()
        sid = step_id(title)
        if sid is None:
            status, note = (
                "not_readable",
                "The review cannot see this step; the agent or owner reports it.",
            )
        elif sid in now_ids:
            status, note = "open", "The review still recommends this."
        else:
            status, note = (
                "resolved",
                "The review no longer recommends this. That is what the review can see, not proof the work is right.",
            )
        steps.append(
            {
                "number": int(number),
                "title": title[:200],
                "recommendation_id": sid,
                "status": status,
                "note": note,
            }
        )
    return steps


def progress(db: Session, source_kind: str, source_id: uuid.UUID, folder: str) -> dict:
    snap = source_svc.load(db, source_kind, source_id, refresh=True)
    target, listed = apply_svc._read_manifest(
        snap.root, folder
    )  # validates the name, the folder and the manifest
    changed = []
    missing = []
    for item in listed:
        state = apply_svc._matches(snap.root / item["path"], item["sha256"])
        if state is None:
            missing.append(item["path"])
        elif not state:
            changed.append(item["path"])
    baseline = _baseline(target)
    findings = snap.review.get("findings") or []
    st = stack_mod.detect_stack(snap.facts, snap.files)
    now_ids = {r["id"] for r in R.recommend(snap.facts, findings, snap.files, st)}
    cmp = compare(baseline, findings, folder)
    return {
        "source": {"kind": snap.kind, "id": snap.source_id, "label": snap.label},
        "folder_name": folder,
        "reviewed_at": snap.review.get("generated_at"),
        "comparison": cmp,
        "steps": plan_progress(target, now_ids),
        "kit": {"files": len(listed), "changed": changed, "missing": missing},
        "limitations": [
            "A fresh read-only review was run; nothing was executed and nothing was written.",
            "Files inside the standards folder itself are left out of the comparison.",
            "Findings are compared by rule and path, so a finding that moves to another file counts as one fixed and one new.",
            "A step is resolved when the review no longer recommends it. Steps about running tests or reporting are not visible to the review.",
        ]
        + (
            [
                "The baseline kept only part of the original findings, so some still-open or fixed items may be missing."
            ]
            if baseline["truncated"]
            else []
        ),
    }
