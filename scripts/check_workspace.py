"""Self-check of the workspace's own instructions and records (ADR 0019 C).

Read-only and standard library only. Errors make the exit status non-zero; warnings report the real value and
are never auto-fixed. Run with ``python scripts/check_workspace.py`` (``make check`` does this).
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALWAYS_LOADED_BUDGET = 8 * 1024
AGENT_KEYS = {"name", "description", "tools", "disallowedTools", "model", "color", "skills", "maxTurns"}
SKILL_KEYS = {"name", "description", "allowed-tools", "disable-model-invocation", "argument-hint"}
USE_WORDS = re.compile(r"\b(use|when|before|after)\b", re.IGNORECASE)
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
TICKED = re.compile(r"`([^`\n]+)`")
PATHISH = re.compile(r"^(?:\.claude/|docs/|backend/|frontend/|README\.md|Makefile)[\w./-]*$")


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def frontmatter(path: Path) -> dict[str, str] | None:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---", 4)
    if end < 0:
        return None
    keys: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, _, value = line.partition(":")
            keys[key.strip()] = value.strip()
    return keys


def check_links(root: Path, report: Report) -> None:
    files = [*(root / ".claude").rglob("*.md"), *(root / "docs").rglob("*.md"), root / "README.md"]
    for path in files:
        if not path.is_file():
            continue
        in_fence = False
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
            if in_fence:
                continue
            for target in LINK.findall(re.sub(r"`[^`]*`", "", line)):
                if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                    continue
                if not (path.parent / target.split("#")[0]).exists():
                    report.errors.append(f"{path.relative_to(root)}:{number}: broken link {target}")


def check_front_matter(root: Path, report: Report) -> None:
    for path in sorted((root / ".claude" / "agents").glob("*.md")):
        keys = frontmatter(path)
        label = path.relative_to(root)
        if keys is None:
            report.errors.append(f"{label}: missing front matter")
            continue
        for key in keys.keys() - AGENT_KEYS:
            report.errors.append(f"{label}: unknown agent key '{key}'")
        for key in ("name", "description", "tools"):
            if key not in keys:
                report.errors.append(f"{label}: missing '{key}'")
        if keys.get("name") and keys["name"] != path.stem:
            report.errors.append(f"{label}: name '{keys['name']}' differs from the file name")
        if keys.get("description") and not USE_WORDS.search(keys["description"]):
            report.warnings.append(f"{label}: description has no 'use when' context")
    for path in sorted((root / ".claude" / "skills").glob("*/SKILL.md")):
        keys = frontmatter(path)
        label = path.relative_to(root)
        if keys is None:
            report.errors.append(f"{label}: missing front matter")
            continue
        for key in keys.keys() - SKILL_KEYS:
            report.errors.append(f"{label}: unknown skill key '{key}'")
        if keys.get("name") != path.parent.name:
            report.errors.append(f"{label}: name does not match its folder")
        if not keys.get("description"):
            report.errors.append(f"{label}: missing description")
        elif not re.search(r"\buse (when|at|for|before|after)\b", keys["description"], re.IGNORECASE):
            report.warnings.append(f"{label}: description lacks 'Use when …' phrasing")


def check_router(root: Path, report: Report) -> None:
    router = root / ".claude" / "ROUTER.md"
    agents = {p.stem for p in (root / ".claude" / "agents").glob("*.md")}
    skills = {p.name for p in (root / ".claude" / "skills").iterdir() if p.is_dir()}
    for number, line in enumerate(router.read_text(encoding="utf-8").splitlines(), 1):
        if not line.startswith("|") or line.startswith("| ---") or line.startswith("| Task type"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 6:
            continue
        for token in TICKED.findall(cells[1]):
            if PATHISH.match(token):
                candidates = [root / token, root / ".claude" / token]
                if not any(c.exists() for c in candidates):
                    report.errors.append(f"ROUTER.md:{number}: '{token}' does not exist")
            elif "/" in token and not token.startswith(("make", "uv ")) and token.endswith(".md"):
                if not (root / ".claude" / token).exists() and not (root / token).exists():
                    report.errors.append(f"ROUTER.md:{number}: '{token}' does not exist")
        for token in TICKED.findall(cells[2]):
            if token not in skills:
                report.errors.append(f"ROUTER.md:{number}: unknown skill '{token}'")
        for token in TICKED.findall(cells[3]) + [t for t in TICKED.findall(cells[4]) if re.fullmatch(r"[a-z]+(-[a-z]+)+", t)]:
            if token not in agents:
                report.errors.append(f"ROUTER.md:{number}: unknown agent '{token}'")


def check_budget(root: Path, report: Report) -> None:
    size = (root / ".claude" / "CLAUDE.md").stat().st_size
    if size > ALWAYS_LOADED_BUDGET:
        report.errors.append(f".claude/CLAUDE.md is {size} bytes; the always-loaded budget is {ALWAYS_LOADED_BUDGET}")


def check_enforced_constraints(root: Path, report: Report) -> None:
    """A constraint written in prose should be enforced by tool restrictions where the tool allows it."""
    for path in sorted((root / ".claude" / "agents").glob("*.md")):
        keys = frontmatter(path) or {}
        body = path.read_text(encoding="utf-8").lower()
        tools = {t.strip() for t in keys.get("tools", "").split(",") if t.strip()}
        denied = keys.get("disallowedTools", "")
        label = path.relative_to(root)
        if "do not commit" in body and "Bash" in tools and "git commit" not in denied:
            report.warnings.append(f"{label}: says 'do not commit' but disallowedTools has no git commit entry")
        if re.search(r"do not (write|edit)", body) and ("Write" in tools or "Edit" in tools):
            report.warnings.append(f"{label}: says it does not write files but has Write or Edit")
        if re.search(r"do not (write|edit) files", body) and "Edit" not in denied and "Write" not in denied:
            report.warnings.append(f"{label}: 'do not write files' is prose only; add Edit and Write to disallowedTools")


def check_drift(root: Path, report: Report) -> None:
    adrs = sorted((root / "docs" / "DECISIONS").glob("[0-9][0-9][0-9][0-9]-*.md"))
    numbers = [int(p.name[:4]) for p in adrs]
    if len(numbers) != len(set(numbers)):
        report.errors.append("docs/DECISIONS has duplicate ADR numbers")
    reserved = set(re.findall(r"\b(\d{4}) (?:is|stays) reserved|(\d{4}) stays reserved", " ".join(p.read_text(encoding="utf-8") for p in adrs)))
    reserved_numbers = {int(n) for pair in reserved for n in pair if n}
    for missing in sorted(set(range(1, max(numbers) + 1)) - set(numbers) - reserved_numbers):
        report.warnings.append(f"docs/DECISIONS has no ADR {missing:04d} and none is declared reserved")
    for path in adrs:
        text = path.read_text(encoding="utf-8")
        if not re.search(r"^- \*\*Status:\*\*", text, re.MULTILINE):
            report.warnings.append(f"{path.relative_to(root)}: no Status line")
    versions = sorted((root / "backend" / "migrations" / "versions").glob("[0-9][0-9][0-9][0-9]_*.py"))
    if versions:
        latest = versions[-1].name[:4]
        for doc in ("docs/DATABASE_DESIGN.md", "docs/IMPLEMENTATION_ROADMAP.md"):
            if latest not in (root / doc).read_text(encoding="utf-8"):
                report.warnings.append(f"{doc} does not mention the latest migration {latest}")
    roadmap = (root / "docs" / "IMPLEMENTATION_ROADMAP.md").read_text(encoding="utf-8")
    newest_adr = max(numbers)
    if f"{newest_adr:04d}" not in roadmap and f"ADR {newest_adr}" not in roadmap:
        report.warnings.append(f"docs/IMPLEMENTATION_ROADMAP.md does not mention ADR {newest_adr:04d}")


def run(root: Path = ROOT) -> Report:
    report = Report()
    for check in (check_links, check_front_matter, check_router, check_budget, check_enforced_constraints, check_drift):
        check(root, report)
    return report


def main() -> int:
    report = run()
    for warning in report.warnings:
        print(f"warning: {warning}")
    for error in report.errors:
        print(f"error: {error}")
    print(f"workspace check: {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
