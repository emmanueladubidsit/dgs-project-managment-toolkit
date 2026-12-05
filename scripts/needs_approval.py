"""Does this change need the owner's approval first? (ADR 0019 C5)

Reads ``git diff`` locally and mirrors the "seek approval before" list in ``.claude/CLAUDE.md``. It only reports
reasons: it never blocks anything and it never approves anything. Usage: ``python scripts/needs_approval.py
[git diff arguments]`` (default: the working tree against HEAD).
"""

from __future__ import annotations

import re
import subprocess
import sys

DEPENDENCY_FILES = ("backend/pyproject.toml", "backend/uv.lock", "frontend/package.json", "frontend/package-lock.json")
SECURITY_PATH = re.compile(r"(auth|security|request_guard|secrets?|privacy|cors)", re.IGNORECASE)


def classify(changes: list[tuple[str, str]], added_lines: dict[str, list[str]]) -> list[str]:
    """``changes`` is (status, path) pairs from ``git diff --name-status``; returns human-readable reasons."""
    reasons: list[str] = []
    for status, path in changes:
        if path.startswith("backend/migrations/versions/") and status.startswith("A"):
            reasons.append(f"New database migration: {path} (changes the database structure)")
        elif path in DEPENDENCY_FILES and status.startswith("M"):
            declared = [ln for ln in added_lines.get(path, []) if re.search(r'["\']?[\w@./-]+["\']?\s*[:=<>~^]', ln)]
            if declared and not path.endswith(("uv.lock", "package-lock.json")):
                reasons.append(f"Dependency manifest changed: {path} (new or changed dependency)")
        if status.startswith("D"):
            reasons.append(f"File removed: {path} (removing existing functionality needs approval)")
        if path.startswith(".claude/") and not status.startswith("D") and path != ".claude/CLAUDE.md":
            if path.startswith(".claude/governance/") or path.startswith(".claude/agents/") or path == ".claude/ROUTER.md":
                reasons.append(f"Governance or agent configuration changed: {path}")
        if path == ".claude/CLAUDE.md":
            reasons.append("Permanent instructions changed: .claude/CLAUDE.md")
        if SECURITY_PATH.search(path) and path.startswith(("backend/app/", "frontend/src/")) and not status.startswith("D"):
            reasons.append(f"Touches an authentication, security or privacy path: {path}")
        if path.startswith("backend/app/api/") and status.startswith("D"):
            reasons.append(f"API module removed: {path} (external contract change)")
    for path, lines in added_lines.items():
        if path.startswith("backend/app/") and any(re.search(r"\b(httpx|requests|urllib3?)\b.*(get|post|request)\(", ln) for ln in lines):
            reasons.append(f"New outbound network call in {path} (external integration or traffic)")
    return list(dict.fromkeys(reasons))


def _git(args: list[str]) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def main(argv: list[str]) -> int:
    diff_args = argv or ["HEAD"]
    changes = [tuple(line.split("\t", 1)) for line in _git(["diff", "--name-status", *diff_args]).splitlines() if "\t" in line]
    untracked = [("A", p) for p in _git(["ls-files", "--others", "--exclude-standard"]).splitlines()]
    changes += untracked
    added: dict[str, list[str]] = {}
    current = ""
    for line in _git(["diff", "-U0", *diff_args]).splitlines():
        if line.startswith("+++ b/"):
            current = line[6:]
        elif line.startswith("+") and not line.startswith("+++") and current:
            added.setdefault(current, []).append(line[1:])
    reasons = classify(changes, added)
    if not reasons:
        print("No approval triggers found in this diff (this is not an approval).")
        return 0
    print("Owner approval is likely needed before merging, because:")
    for reason in reasons:
        print(f"  - {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
