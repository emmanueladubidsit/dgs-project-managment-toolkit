"""Local folder source (ADR 0015): the folder is read in place — no copy, no clone, no
credentials, no temporary folder. Path rules are exactly those of registered document folders
(ADR 0005, `services.files.validate_root`). The only subprocesses are two fixed, read-only git
commands (`rev-parse HEAD`, `status --porcelain`) run with hooks and file-system monitors off."""

import os
import re
import subprocess
from pathlib import Path

from app.services import files
from app.services.files import PathError, validate_root
from app.services.repo_analyzer.safe_read import read_regular
from app.services.repo_analyzer.url import RepoAnalyzerError

GIT_TIMEOUT_SECONDS = 20
LABEL_LIMIT = 100
# A repository whose own git configuration defines filters, diff drivers or includes could make
# `git status` run a program, so the uncommitted-changes check is skipped for it.
RISKY_GIT_CONFIG = re.compile(r"(?im)^\s*\[\s*(filter|diff|difftool|include|includeif)\b|fsmonitor")
GIT_CONFIG_MAX_BYTES = 64 * 1024  # a larger configuration (or one that cannot be read) is risky
ATTRIBUTES_MAX_BYTES = 256 * 1024
FILTER_ATTRIBUTE = re.compile(r"(?m)^[^#\n]*\bfilter\s*=")
GENERIC_REFUSAL = (
    "That folder cannot be used. Check the path and choose a project folder you can read."
)
# Sensitive folders directly inside the home folder (and anything below them). Applies to the
# repository analyzer only; registered document folders keep the rules of ADR 0005.
SENSITIVE_HOME_FOLDERS = (
    ".ssh", ".aws", ".gnupg", ".gpg", ".kube", ".config", ".docker", ".azure", ".gcloud",
    ".password-store", ".npm", ".m2", ".gradle", ".cargo", ".terraform.d", ".oci", "Library",
)  # fmt: skip
OTHER_USER_AREAS = (Path("/Users"), Path("/home"))
NEVER_ANALYSED = (Path("/Volumes"), Path("/home"), Path("/root"))
GIT_COMMANDS = ("rev-parse", "status")  # the complete list of git sub-commands ever run


def validate_folder(raw: str) -> Path:
    """The resolved real folder, or a RepoAnalyzerError with a message safe to show."""
    if not isinstance(raw, str) or "\x00" in raw:
        raise RepoAnalyzerError("Enter a folder path.")
    if not raw.strip():
        raise RepoAnalyzerError("Enter a folder path.")
    try:
        real = validate_root(raw)
    except (PathError, OSError, ValueError) as e:
        # One message for "does not exist", "not permitted" and "system folder": the answer must
        # not tell a caller which paths exist on this computer.
        raise RepoAnalyzerError(GENERIC_REFUSAL) from e
    if _denied(real):
        raise RepoAnalyzerError(GENERIC_REFUSAL)
    return real


def _denied(real: Path) -> bool:
    """Extra refusals for the analyzer (identity-based, so case variants cannot dodge them)."""
    home = files.HOME
    sensitive = [home / name for name in SENSITIVE_HOME_FOLDERS]
    if files.is_same_or_inside(real, sensitive):
        return True
    never = [p for p in NEVER_ANALYSED if p.exists()]
    never_ids = {files.file_id(p) for p in never}
    if files.file_id(real) in never_ids - {None}:
        return True
    in_user_area = files.is_same_or_inside(real, [p for p in OTHER_USER_AREAS if p.exists()])
    return in_user_area and not files.is_same_or_inside(real, [home])


def folder_label(root: Path) -> str:
    """Display name only (never the full path)."""
    return (root.name or "folder")[:LABEL_LIMIT]


def _git_env() -> dict[str, str]:
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": "/nonexistent",
        "XDG_CONFIG_HOME": "/nonexistent",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "LC_ALL": "C",
    }


def git_command(root: Path, *args: str) -> list[str]:
    if args[0] not in GIT_COMMANDS:
        raise ValueError("Only fixed read-only git commands may run.")
    return [
        "git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
        "--no-optional-locks", "-C", str(root), *args,
    ]  # fmt: skip


def _run_git(root: Path, *args: str) -> str | None:
    try:
        out = subprocess.run(  # noqa: S603 — fixed argument list, no shell
            git_command(root, *args),
            env=_git_env(),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=GIT_TIMEOUT_SECONDS,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def _config_is_risky(root: Path) -> bool:
    """True when `git status` might run a program named by the repository itself. Fails closed:
    an unreadable, oversized or linked configuration counts as risky."""
    git_dir = root / ".git"
    if git_dir.is_symlink() or not git_dir.is_dir():
        return True  # a worktree or submodule pointer: do not follow it
    config = read_regular(git_dir / "config", GIT_CONFIG_MAX_BYTES)
    if config is None or len(config) > GIT_CONFIG_MAX_BYTES:
        return True
    if RISKY_GIT_CONFIG.search(config.decode("utf-8", "replace")):
        return True
    for attributes in (root / ".gitattributes", git_dir / "info" / "attributes"):
        if not os.path.lexists(attributes):
            continue
        raw = read_regular(attributes, ATTRIBUTES_MAX_BYTES)
        if raw is None or len(raw) > ATTRIBUTES_MAX_BYTES:
            return True
        if FILTER_ATTRIBUTE.search(raw.decode("utf-8", "replace")):
            return True
    return False


def git_info(root: Path) -> dict | None:
    """{commit, uncommitted_changes} or None when the folder is not a git working tree.
    No author names, messages or paths are read."""
    git_dir = root / ".git"
    if not git_dir.exists():
        return None
    sha = (_run_git(root, "rev-parse", "HEAD") or "").strip()
    if len(sha) not in (40, 64):
        sha = ""
    dirty: bool | None = None
    if sha and not _config_is_risky(root):
        status = _run_git(root, "status", "--porcelain=v1", "--untracked-files=normal")
        dirty = None if status is None else bool(status.strip())
    return {"commit": sha or None, "uncommitted_changes": dirty}
