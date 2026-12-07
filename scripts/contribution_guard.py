"""Contribution guard (ADR 0021): what a change may contain, and who may make it.

Standard library only; read-only. Used by the git hooks (`scripts/git-hooks/`), the Claude Code hook
(`.claude/hooks/guard.py`) and CI (`.github/workflows/guard.yml`), so one set of rules applies everywhere.

Two tiers:
  * NEVER_COMMIT   - blocked for everyone, owner included (secrets, virtualenvs, dumps, local agent state).
  * OWNER_ONLY     - blocked for contributors, allowed for the owners named in `.claude/OWNERS`
                     (tooling, dependencies, styling, migrations, new modules, agent configuration,
                     internal documents). A contributor proposes these as a suggestion instead.

Usage:
    python scripts/contribution_guard.py --staged                  # pre-commit
    python scripts/contribution_guard.py --base origin/main        # pre-push / CI (base...HEAD)
    python scripts/contribution_guard.py --base origin/main --actor some-login
    python scripts/contribution_guard.py --check-path backend/pyproject.toml   # for editor hooks
"""

from __future__ import annotations

import argparse
import fnmatch
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# --- Tier 1: never committed by anyone --------------------------------------------------------------
NEVER_COMMIT = [
    (r"(^|/)\.env($|\.(?!example$))", "an environment file (may hold secrets); commit `.env.example` instead"),
    (r"(^|/)(\.?venv|env|virtualenv)/", "a virtual environment"),
    (r"(^|/)(node_modules|__pycache__|\.next|\.pytest_cache|\.ruff_cache)/", "generated or installed files"),
    (r"\.(pem|key|p12|pfx|jks)$", "a key or certificate file"),
    (r"\.(dump|sql\.gz|sqlite3?|db)$", "a database dump or database file"),
    (r"(^|/)(backups|recordings|graphify-out)/", "local data or generated output"),
    (r"(^|/)\.claude/(settings\.local\.json|memory/|feedback/|projects/)", "personal Claude Code state"),
    (r"(^|/)\.DS_Store$", "an operating-system file"),
    (r"(^|/)docker-compose\.projects\.yml$", "a machine-specific compose file"),
]

# --- Tier 2: owner approval first --------------------------------------------------------------------
# Markdown that IS part of the application's documentation; any other Markdown is internal (owner-only).
APPLICATION_DOCS = {
    "README.md",
    "CONTRIBUTING.md",
    "docs/USER_GUIDE.md",
    "docs/API_DESIGN.md",
    "docs/DATABASE_DESIGN.md",
    "docs/ARCHITECTURE.md",
    "docs/DEVELOPMENT_SETUP.md",
    "docs/SECURITY_AND_PRIVACY.md",
    "docs/TESTING_STRATEGY.md",
    "docs/DESIGN_SYSTEM.md",
}
OWNER_ONLY = [
    (r"^\.claude/", "agent configuration and governance"),
    (r"^\.github/", "repository automation, templates and ownership"),
    (r"^scripts/", "project tooling scripts"),
    (r"^(Makefile|docker-compose.*\.ya?ml|.*Dockerfile.*)$", "build, container or run tooling"),
    (r"(^|/)(pyproject\.toml|uv\.lock|package\.json|package-lock\.json)$", "dependencies"),
    (r"(^|/)(tsconfig.*\.json|next\.config\.[cm]?[jt]s|postcss\.config\.[cm]?[jt]s|tailwind\.config\.[cm]?[jt]s|"
     r"eslint\.config\.[cm]?[jt]s|components\.json|alembic\.ini|playwright\.config\.[jt]s|vitest\.config\.[cm]?[jt]s)$",
     "build, lint, framework or styling configuration"),
    (r"\.(css|scss|sass|less)$", "styling"),
    (r"^backend/migrations/versions/", "a database migration"),
    (r"^extension/manifest\.json$", "browser-extension permissions"),
    (r"^docs/DECISIONS/", "an architecture decision record"),
]
# A path is a new module when it is added and its package or route did not exist on the base branch.
MODULE_ROOTS = [
    (r"^backend/app/(api|models)/[^/]+\.py$", "a new API or model module"),
    (r"^backend/app/services/[^/]+/", "a new service package"),
    (r"^frontend/src/app/[^/]+/page\.tsx$", "a new page or route"),
]

OWNERS_FILE = ".claude/OWNERS"


def read_owners(text: str) -> set[str]:
    return {ln.strip().lower() for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")}


def is_internal_markdown(path: str) -> bool:
    return path.endswith(".md") and path not in APPLICATION_DOCS and not path.startswith(("frontend/", "backend/", "extension/"))


def module_unit(path: str) -> str:
    """The package or route a file belongs to: its own path for API and model modules, else its folder."""
    parts = path.split("/")
    if path.startswith(("backend/app/api/", "backend/app/models/")):
        return path
    if path.startswith("backend/app/services/"):
        return "/".join(parts[:4]) + "/"
    return "/".join(parts[:4]) + "/"  # frontend/src/app/<route>/


def classify(path: str, status: str = "M", existing: set[str] | None = None) -> list[tuple[str, str]]:
    """Return [(tier, reason)] for one changed path. ``status`` is the git letter; ``existing`` the base tree."""
    hits: list[tuple[str, str]] = []
    if status.startswith("D"):
        return hits  # removing a forbidden file is always fine
    for pattern, reason in NEVER_COMMIT:
        if re.search(pattern, path):
            hits.append(("never", reason))
    for pattern, reason in OWNER_ONLY:
        if re.search(pattern, path):
            hits.append(("owner", reason))
    if is_internal_markdown(path) and not any(t == "owner" for t, _ in hits):
        hits.append(("owner", "an internal document (not part of the application's documentation)"))
    if status.startswith("A") and existing is not None:
        for pattern, reason in MODULE_ROOTS:
            if re.search(pattern, path):
                unit = module_unit(path)
                if not any(e.startswith(unit) for e in existing):
                    hits.append(("owner", reason))
                break
    return hits


def violations(
    changes: list[tuple[str, str]], is_owner: bool, existing: set[str] | None = None
) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for status, path in changes:
        for tier, reason in classify(path, status, existing):
            if tier == "never" or not is_owner:
                out.append((tier, path, reason))
    return list(dict.fromkeys(out))


def _git(args: list[str], check: bool = True) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT)
    if check and result.returncode != 0:
        raise SystemExit(result.stderr.strip() or "git failed")
    return result.stdout


def owners_from(ref: str | None) -> set[str]:
    """Owners are read from the BASE branch in CI so a pull request cannot add itself as an owner."""
    if ref:
        text = _git(["show", f"{ref}:{OWNERS_FILE}"], check=False)
        if text:
            return read_owners(text)
    path = ROOT / OWNERS_FILE
    return read_owners(path.read_text(encoding="utf-8")) if path.exists() else set()


def current_actor() -> set[str]:
    names = {_git(["config", "user.name"], check=False).strip().lower(), _git(["config", "user.email"], check=False).strip().lower()}
    return {n for n in names if n}


def parse_name_status(text: str) -> list[tuple[str, str]]:
    changes = []
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) >= 2:
            changes.append((parts[0], parts[-1]))
    return changes


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--staged", action="store_true", help="check the staged changes (pre-commit)")
    parser.add_argument("--base", help="check base...HEAD (pre-push and CI)")
    parser.add_argument("--actor", help="GitHub login or git name of the author (default: git config)")
    parser.add_argument("--check-path", help="classify one path and print the result")
    args = parser.parse_args(argv)

    if args.check_path:
        owners = owners_from(None)
        actors = {args.actor.lower()} if args.actor else current_actor()
        is_owner = bool(actors & owners)
        found = violations([("M", args.check_path)], is_owner)
        for tier, path, reason in found:
            print(f"{tier}: {path}: {reason}")
        return 1 if found else 0

    if args.staged:
        changes = parse_name_status(_git(["diff", "--cached", "--name-status", "--no-renames"]))
        existing = set(_git(["ls-tree", "-r", "--name-only", "HEAD"], check=False).splitlines())
        owners = owners_from(None)
    elif args.base:
        changes = parse_name_status(_git(["diff", "--name-status", "--no-renames", f"{args.base}...HEAD"]))
        existing = set(_git(["ls-tree", "-r", "--name-only", args.base], check=False).splitlines())
        owners = owners_from(args.base)
    else:
        parser.error("use --staged, --base or --check-path")

    actors = {args.actor.lower()} if args.actor else current_actor()
    is_owner = bool(actors & owners)
    found = violations(changes, is_owner, existing)
    if not found:
        print(f"contribution guard: ok ({'owner' if is_owner else 'contributor'}, {len(changes)} changed path(s))")
        return 0
    print(f"contribution guard: {len(found)} problem(s) for a {'owner' if is_owner else 'contributor'}:")
    for tier, path, reason in found:
        advice = "never commit this" if tier == "never" else "needs the owner's approval first: propose it as a suggestion"
        print(f"  - {path}: {reason} ({advice})")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
