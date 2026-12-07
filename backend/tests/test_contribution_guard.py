"""Tests for scripts/contribution_guard.py and .claude/hooks/guard.py (ADR 0021). No database needed."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


guard = load("contribution_guard", ROOT / "scripts" / "contribution_guard.py")
HOOK = ROOT / ".claude" / "hooks" / "guard.py"


@pytest.mark.parametrize(
    "path",
    [
        ".env",
        "backend/.env",
        ".env.local",
        "venv/lib/x.py",
        "backend/.venv/bin/python",
        "node_modules/a/b.js",
        "keys/server.pem",
        "backups/x.dump",
        "graphify-out/graph.json",
        ".claude/settings.local.json",
        ".claude/memory/a.md",
        "docker-compose.projects.yml",
        ".DS_Store",
    ],
)
def test_never_commit_applies_to_owner_too(path):
    assert any(t == "never" for t, _, _ in guard.violations([("A", path)], is_owner=True))


@pytest.mark.parametrize(
    "path",
    [
        ".env.example",
        "backend/.env.example",
        "backend/app/main.py",
        "README.md",
        "docs/USER_GUIDE.md",
    ],
)
def test_ordinary_files_are_allowed_for_contributors(path):
    assert guard.violations([("M", path)], is_owner=False) == []


@pytest.mark.parametrize(
    ("path", "word"),
    [
        (".claude/CLAUDE.md", "agent"),
        (".github/workflows/guard.yml", "automation"),
        ("Makefile", "tooling"),
        ("backend/pyproject.toml", "dependencies"),
        ("frontend/package.json", "dependencies"),
        ("frontend/src/app/globals.css", "styling"),
        ("frontend/tailwind.config.ts", "configuration"),
        ("backend/migrations/versions/0099_x.py", "migration"),
        ("docs/DECISIONS/0099-x.md", "decision"),
        ("docs/IMPLEMENTATION_ROADMAP.md", "internal"),
        ("NOTES.md", "internal"),
        ("scripts/x.py", "tooling"),
    ],
)
def test_owner_only_paths_block_contributors_but_not_owners(path, word):
    found = guard.violations([("M", path)], is_owner=False)
    assert found and word in found[0][2]
    assert guard.violations([("M", path)], is_owner=True) == []


def test_removing_a_forbidden_file_is_fine():
    assert guard.violations([("D", ".env")], is_owner=False) == []


def test_new_modules_are_detected_only_when_new():
    existing = {
        "backend/app/api/ai.py",
        "backend/app/services/ai/provider.py",
        "frontend/src/app/tasks/page.tsx",
    }
    assert guard.violations([("A", "backend/app/api/billing.py")], False, existing)
    assert guard.violations([("A", "backend/app/services/billing/core.py")], False, existing)
    assert guard.violations([("A", "frontend/src/app/billing/page.tsx")], False, existing)
    assert guard.violations([("A", "backend/app/services/ai/extra.py")], False, existing) == []


def test_owners_file_parsing_ignores_comments():
    assert guard.read_owners("# c\n\nAlice\n  bob@x.org \n") == {"alice", "bob@x.org"}


def test_repository_owner_file_names_the_owner():
    assert "emmanueladubidsit" in guard.owners_from(None)


def run_hook(payload):
    return subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(payload), capture_output=True, text=True
    )


def bash(command):
    return {"cwd": str(ROOT), "tool_name": "Bash", "tool_input": {"command": command}}


def test_hook_blocks_force_push_to_main_and_staging_secrets():
    assert run_hook(bash("git push --force origin main")).returncode == 2
    assert run_hook(bash("git add .env")).returncode == 2
    assert run_hook(bash("git add -f venv/lib")).returncode == 2
    assert run_hook(bash("make check && git add backend/.env.local")).returncode == 2
    assert run_hook(bash("git status")).returncode == 0
    assert run_hook(bash("git add backend/app/main.py")).returncode == 0


def test_hook_ignores_text_that_only_mentions_git():
    assert run_hook(bash("echo 'git add -f .env'")).returncode == 0
    assert run_hook(bash("cat <<'EOF'\ngit push --force origin main\nEOF")).returncode == 0


def test_hook_fails_closed_on_bad_input():
    result = subprocess.run(
        [sys.executable, str(HOOK)], input="not json", capture_output=True, text=True
    )
    assert result.returncode == 2


def test_hook_ignores_other_tools_and_outside_paths():
    assert (
        run_hook(
            {"cwd": str(ROOT), "tool_name": "Read", "tool_input": {"file_path": "/etc/hosts"}}
        ).returncode
        == 0
    )
    assert (
        run_hook(
            {"cwd": str(ROOT), "tool_name": "Write", "tool_input": {"file_path": "/tmp/x.txt"}}
        ).returncode
        == 0
    )


def test_hook_blocks_a_never_commit_write_even_for_the_owner():
    payload = {
        "cwd": str(ROOT),
        "tool_name": "Write",
        "tool_input": {"file_path": str(ROOT / "backend" / ".env.local")},
    }
    assert run_hook(payload).returncode == 2


def test_settings_json_is_valid_and_wires_the_hook():
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text())
    assert "guard.py" in settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
    assert "Read(./.env)" in settings["permissions"]["deny"]
