#!/usr/bin/env python3
"""Claude Code PreToolUse guard (ADR 0021). Exit 2 blocks the tool call; stderr is shown to Claude.

Contributors (anyone not in .claude/OWNERS): no commit or push on main/master, no --no-verify, no edits to
owner-only paths (tooling, dependencies, styling, migrations, .claude, .github, internal documents).
Everyone, owners included: no force-push to main/master, no staging of never-commit files.
Reads JSON on stdin; fails closed on an unreadable input for Bash and Edit/Write.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import contribution_guard as guard  # noqa: E402


def git(*args: str, cwd: str) -> str:
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True).stdout.strip()


def block(message: str) -> None:
    print(f"Blocked by the project's contribution rules: {message}", file=sys.stderr)
    sys.exit(2)


def main() -> None:
    try:
        event = json.load(sys.stdin)
    except Exception:
        block("the hook could not read its input, so it refuses to continue")
    tool = event.get("tool_name", "")
    cwd = event.get("cwd") or str(ROOT)
    owners = guard.owners_from(None)
    me = {git("config", "user.name", cwd=cwd).lower(), git("config", "user.email", cwd=cwd).lower()} - {""}
    is_owner = bool(me & owners)

    if tool in {"Edit", "Write", "NotebookEdit", "MultiEdit"}:
        path = (event.get("tool_input") or {}).get("file_path", "")
        try:
            rel = str(Path(path).resolve().relative_to(ROOT))
        except ValueError:
            return  # outside the repository: not this guard's concern
        for tier, _, reason in guard.violations([("M", rel)], is_owner):
            hint = "never commit or write this" if tier == "never" else "a contributor may not change this; write a suggestion for the owner instead"
            block(f"{rel} is {reason} ({hint}).")
        return

    if tool != "Bash":
        return
    raw = (event.get("tool_input") or {}).get("command", "")
    branch = git("rev-parse", "--abbrev-ref", "HEAD", cwd=cwd)
    on_main = branch in {"main", "master"}
    for cmd in git_commands(raw):
        names_main = bool(re.search(r"(^|[\s:/])(main|master)(\s|$)", cmd))
        if re.match(r"git\s+push\b", cmd) and re.search(r"(--force\b|\s-f\b|--force-with-lease\b)", cmd) and (on_main or names_main):
            block("force-pushing main is never allowed.")
        if not is_owner:
            if re.match(r"git\s+commit\b", cmd) and on_main:
                block("contributors do not commit on main. Create a branch (git switch -c feature/<name>) first.")
            if re.match(r"git\s+push\b", cmd) and (on_main or names_main):
                block("contributors do not push to main. Push your branch and open a pull request.")
            if re.search(r"--no-verify|--no-gpg-sign", cmd):
                block("contributors may not skip the commit and push checks.")
        if re.match(r"git\s+add\b", cmd):
            tokens = cmd.split()[2:]
            if any(t in {"-f", "--force"} for t in tokens):
                block("git add --force is refused: it would add files the repository deliberately ignores.")
            for token in tokens:
                if not token.startswith("-") and any(t == "never" for t, _ in guard.classify(token.strip("'\""), "A")):
                    block(f"{token} must never be committed (secrets, virtualenvs, dumps or personal agent state).")


def git_commands(raw: str) -> list[str]:
    """The git commands a shell line would actually run. Here-document bodies are dropped and the line is split
    on ;, &&, || and | so quoted prose or a here-document that merely mentions git is not taken for a command."""
    text = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\s*\1\b", "", raw, flags=re.DOTALL)
    found = []
    for part in re.split(r"&&|\|\||;|\||\n", text):
        part = re.sub(r"^\s*[({]?\s*(\w+=\S+\s+)*", "", part).strip()
        if re.match(r"git\s", part):
            found.append(part)
    return found


if __name__ == "__main__":
    main()
