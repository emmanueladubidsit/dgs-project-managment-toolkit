# ruff: noqa: E501  (template wording and rule text are one sentence per line)
"""Reviewed templates for the kit's files (ADR 0020, section 1). Fixed wording plus project facts
that have been through `safe_text` (escaped as plain text or placed in a code span). Nothing from
the project is executed or used as a template, and review-baseline.json holds only rule id,
severity, category, path and line: no secret values, no code bodies, no finding text."""

import json

from app.services.repo_analyzer.review import thresholds as T
from app.services.standards_adoption import recommendations as R
from app.services.standards_adoption import stack as stack_mod
from app.services.standards_adoption.check_script import CHECK_STANDARDS_PY
from app.services.standards_adoption.safe_text import code, md, one_line

BASELINE_MAX_ROWS = 1500
BASELINE_PATH_MAX = 300
BASELINE_MAX_BYTES = 100 * 1024  # leaves room for the other files inside the 200 KB total
AGENT_TARGETS = {"claude_code": "CLAUDE.md", "generic": "AGENTS.md"}
KIT_FILES = (
    "README.md", "AGENT_INSTRUCTIONS.md", "adoption-plan.md", "target-structure.md",
    "code-hygiene.md", "collaboration.md", "review-baseline.json", "check_standards.py",
    "manifest.json",
)  # fmt: skip
HANDOVER = (
    "Read {folder}/AGENT_INSTRUCTIONS.md and follow adoption-plan.md one step at a time; "
    "run the tests after each step."
)


def lines(*parts: str) -> str:
    return "\n".join(parts).rstrip() + "\n"


def _stack_summary(st: dict) -> str:
    bits = [
        ("Language", st["language"]),
        ("Frameworks", ", ".join(st["frameworks"]) or None),
        ("Test runner", st["test_runner"]),
        ("Package manager", st["package_manager"]),
        ("Lint", ", ".join(st["lint_tools"]) or None),
        ("Format", ", ".join(st["format_tools"]) or None),
    ]
    rows = [f"- {k}: {md(v)}" for k, v in bits if v]
    if not rows:
        rows = ["- No language or framework was detected; the guidance here is generic."]
    if st.get("note"):
        rows.append(f"- Note: {md(st['note'])}")
    return "\n".join(rows)


def _conventions(items: list[dict]) -> str:
    if not items:
        return "- None were detected."
    return "\n".join(f"- {md(i['label'])}: {md(i['detail'])}" for i in items)


def readme(c: dict) -> str:
    folder = c["folder"]
    return lines(
        f"# {md(folder)}: engineering standards",
        "",
        f"This folder was prepared for {md(c['label'])} from a rule-based review. It holds the instructions and standards that "
        "any developer or coding agent should follow, in plain Markdown, readable without the workspace that produced it.",
        "",
        "## Files",
        "",
        "- [AGENT_INSTRUCTIONS.md](AGENT_INSTRUCTIONS.md): the one instruction file for a coding agent.",
        "- [adoption-plan.md](adoption-plan.md): the approved steps, in order, one small step at a time.",
        "- [target-structure.md](target-structure.md): the layout the project should converge on.",
        "- [code-hygiene.md](code-hygiene.md): lint, format, test, naming and size limits.",
        "- [collaboration.md](collaboration.md): contribution, branching, review and documentation conventions.",
        "- review-baseline.json: the review behind the plan (rule, path and line only; no secrets, no code).",
        "- check_standards.py: a read-only check of this folder (`python3 check_standards.py`).",
        "- manifest.json: every file this kit added, with its SHA-256.",
        "",
        "## How to use it",
        "",
        "Give your agent this sentence:",
        "",
        f"> {HANDOVER.format(folder=folder)}",
        "",
        "## Approval",
        "",
        "The project owner approved this folder before it was written. The approval time is recorded in manifest.json "
        "(`approved_at`). The kit is committed like any other change; the workspace never commits for you.",
        "",
        "## What the project already had",
        "",
        "Existing conventions are kept unless the owner chooses otherwise:",
        "",
        _conventions(c["conventions"]),
    )


def agent_instructions(c: dict) -> str:
    folder, st = c["folder"], c["stack"]
    cmd = st["commands"]
    return lines(
        "# Agent instructions",
        "",
        "Read this file first, then [adoption-plan.md](adoption-plan.md). It applies to any coding agent.",
        "",
        "## Read order",
        "",
        "1. This file.",
        "2. [adoption-plan.md](adoption-plan.md): your task list.",
        "3. [target-structure.md](target-structure.md) and [code-hygiene.md](code-hygiene.md): the targets and limits.",
        "4. [collaboration.md](collaboration.md): how changes are submitted.",
        "5. The project's own README and any existing agent instruction files, which stay in force.",
        "",
        "## Detected stack",
        "",
        _stack_summary(st),
        "",
        "Commands for this stack (use the project's own if they differ):",
        "",
        f"- Test: {code(cmd['test'])}",
        f"- Lint: {code(cmd['lint'])}",
        f"- Format: {code(cmd['format'])}",
        "",
        "## Rules",
        "",
        "- Work one step of the plan at a time, one commit per step.",
        "- Run the tests before the first step and after every step. If tests fail, stop and report; do not continue.",
        "- Moving, renaming and splitting must not change behaviour. A step that would change behaviour is out of scope: raise it with the owner.",
        "- Never delete or weaken a test to make a step pass.",
        "- Steps marked Owner action are for the owner. Do not do them.",
        "- Never print, copy, commit or search for secret values. Do not open .env files or key files.",
        "- Do not change git state beyond committing your own step (no force-push, no history rewriting, no branch deletion) unless the owner asks.",
        "- Do not add dependencies, change the licence or change configuration that is not in the plan without asking.",
        "- Existing conventions in the project are kept unless the owner has chosen otherwise.",
        "",
        "## Definition of done for a step",
        "",
        "- The step's own check in the plan passes.",
        "- The full test command passes and the lint command reports nothing new.",
        "- Imports and documents that mention moved files are updated in the same commit.",
        "- The commit message follows the suggestion in the plan.",
        "",
        "## Finishing",
        "",
        f"Run {code('python3 ' + folder + '/check_standards.py')} and ask the owner for a re-review. Report what you did and "
        "what is left; do not claim a step is done unless its check passed.",
    )


def _step(n: int, rec: dict) -> list[str]:
    step = rec["plan_step"]
    owner = " (Owner action)" if rec["advice_only"] else ""
    return [
        f"### Step {n}: {rec['title']}{owner}",
        "",
        f"- Why: {rec['reason']}",
        f"- Effort: {rec['effort']}. Risk: {rec['risk']}.",
        f"- What: {step['action']}",
        f"- Verify: {step['verify']}",
        f"- Suggested commit message: {code(step['commit_message'])}",
        "",
    ]


def adoption_plan(c: dict) -> str:
    cmd = c["stack"]["commands"]
    out = [
        "# Adoption plan",
        "",
        "Approved recommendations, in order. Do one step at a time and commit after each. "
        "If the tests fail, stop the sequence. A step that would change behaviour is out of scope: raise it with the owner.",
        "",
        "### Step 1: Confirm the starting point",
        "",
        "- Why: every later step is judged against a passing baseline.",
        "- What: run the test command and record how many tests pass, fail and are skipped. Change nothing.",
        f"- Verify: {code(cmd['test'])} runs. If it fails before any change, stop and tell the owner.",
        "",
    ]
    n = 2
    for phase in R.PHASES:
        chosen = [r for r in c["chosen"] if r["phase"] == phase]
        if not chosen:
            continue
        out += [f"## {R.PHASE_LABEL[phase]}", ""]
        for rec in chosen:
            out += _step(n, rec)
            n += 1
    if not c["chosen"]:
        out += ["No recommendations were selected; only the final step applies.", ""]
    out += [
        f"### Step {n}: Check and ask for a re-review",
        "",
        "- What: run `python3 check_standards.py` from this folder, then ask the owner to re-run the review so it can compare against review-baseline.json.",
        "- Verify: the check prints OK; the owner's re-review shows which findings are fixed and which remain.",
    ]
    return lines(*out)


def target_structure(c: dict) -> str:
    st = c["stack"]
    standard = stack_mod.STANDARD_FOLDERS.get(st["language"] or "")
    out = ["# Target structure", ""]
    if standard:
        out += [
            f"Detected language: {md(st['language'])}. The usual top-level folders for this stack are:",
            "",
            *[f"- {code(name + '/')}" for name in standard],
            "",
        ]
    else:
        out += [
            "No tailored layout exists for the detected stack. Keep the project's own structure and document it in the README.",
            "",
        ]
    out += [
        "Existing conventions win: a folder that is not in the list stays where it is unless the owner chooses the layout step.",
        "",
        "## Current to target",
        "",
        "| Current folder | Files | Target |",
        "| --- | --- | --- |",
    ]
    counts = stack_mod.file_counts(c["files"])
    for name, n in sorted(counts.items())[:40]:
        known = bool(standard) and name.lower() in standard
        target = "Matches the target" if known else "Keep unless the layout step is chosen"
        out.append(f"| {code(name + '/', 80)} | {n} | {target} |")
    if not counts:
        out.append("| (no folders) | 0 | n/a |")
    chosen = {r["id"] for r in c["chosen"]}
    out += [
        "",
        "Layout step chosen: "
        + ("yes, see the plan." if "std.standard_layout" in chosen else "no."),
    ]
    return lines(*out)


def code_hygiene(c: dict) -> str:
    st, cmd = c["stack"], c["stack"]["commands"]
    return lines(
        "# Code hygiene",
        "",
        "## Commands",
        "",
        f"- Test: {code(cmd['test'])}",
        f"- Lint: {code(cmd['lint'])}",
        f"- Format: {code(cmd['format'])}",
        "",
        f"Tools already in the project: {md(', '.join(st['lint_tools'] + st['format_tools']) or 'none detected')}.",
        "",
        "## Limits the review uses",
        "",
        "These are the review's thresholds; findings above them are signals to look at, not automatic failures.",
        "",
        f"- Function length: long at {T.LONG_FUNCTION_LINES} lines, very long at {T.VERY_LONG_FUNCTION_LINES}.",
        f"- Cyclomatic complexity: complex at {T.COMPLEX_FUNCTION}, very complex at {T.VERY_COMPLEX_FUNCTION}.",
        f"- File length: large at {T.LARGE_FILE_LINES} lines, very large at {T.VERY_LARGE_FILE_LINES}; god file over {T.GOD_FILE_LINES} lines.",
        f"- Class size: over {T.GOD_CLASS_LINES} lines or {T.GOD_CLASS_METHODS} methods.",
        f"- Import hotspots: imported by more than {T.FAN_IN_HOTSPOT} files or importing more than {T.FAN_OUT_HOTSPOT}.",
        f"- Tests: at least {int(T.TEST_NAME_RATIO_LOW * 100)}% of source files should have a same-named test file.",
        "",
        "## Naming and tests",
        "",
        "- Name tests after the unit under test and the behaviour checked.",
        "- A bug fix starts with a test that fails for the bug.",
        "- Follow the naming style the code already uses; do not rename for taste.",
        "",
        "## Secrets",
        "",
        "- Secrets never go in the repository. Configuration holds references; values live in the environment or a secret store.",
    )


def collaboration(c: dict) -> str:
    return lines(
        "# Collaboration",
        "",
        "## Contribution",
        "",
        "- Small changes, one purpose each, with tests.",
        "- Describe what changed, why, and how it was checked.",
        "- Update documents in the same change as the code they describe.",
        "",
        "## Branching and review",
        "",
        "- Work on a branch, not on the default branch. Use the project's own branch naming if it has one.",
        "- Every change is reviewed by a person before it merges. The reviewer runs the checks, not only reads the diff.",
        "",
        "## Decisions and documents",
        "",
        "- Record a significant decision as a short decision record (context, decision, consequences) in the docs folder.",
        "- Keep the README accurate: what it is, how to run it, how to test it.",
        "",
        "## Onboarding and reuse",
        "",
        "- A new person reads the README, then this folder, then runs the tests.",
        "- Another team can reuse this folder as it is: it holds no project secrets and names no private systems.",
        "",
        "## Existing conventions",
        "",
        _conventions(c["conventions"]),
    )


def baseline(c: dict) -> str:
    """Rule id, severity, category, path and line of every finding. Nothing else."""
    rows = []
    for f in c["findings"]:
        base = {"rule_id": f["rule_id"], "severity": f["severity"], "category": f["category"]}
        evidence = f.get("evidence") or [{"path": None, "line": None}]
        for e in evidence:
            path = e.get("path")
            rows.append({
                **base,
                "path": None if path is None else str(path)[:BASELINE_PATH_MAX],
                "line": e.get("line") if isinstance(e.get("line"), int) else None,
            })  # fmt: skip
    kept: list[dict] = []
    used = 0
    for row in rows[:BASELINE_MAX_ROWS]:
        used += len(json.dumps(row, indent=2)) + 40  # indentation inside the list
        if used > BASELINE_MAX_BYTES:
            break
        kept.append(row)
    truncated = len(kept) < len(rows)
    review = c["review"]
    doc = {
        "baseline_version": 1,
        "review_version": review.get("version"),
        "review_generated_at": review.get("generated_at"),
        "summary": review.get("summary"),
        "rows_truncated": truncated,
        "rows": kept,
        "note": "Locations and rule ids only. No secret values, code bodies or finding text are stored.",
    }
    return json.dumps(doc, indent=2, ensure_ascii=True) + "\n"


def pointer(folder: str) -> str:
    return lines(
        "# Agent instructions",
        "",
        f"Read `{folder}/AGENT_INSTRUCTIONS.md` first, then follow `{folder}/adoption-plan.md` one step at a time.",
    )


def check_script() -> str:
    return CHECK_STANDARDS_PY


def label_for_manifest(value: str) -> str:
    return one_line(value, 100)
