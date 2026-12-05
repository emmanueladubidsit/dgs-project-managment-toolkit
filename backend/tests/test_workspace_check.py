"""Tests for scripts/check_workspace.py and scripts/needs_approval.py (ADR 0019 C). No database needed."""

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


check = load("check_workspace")
approval = load("needs_approval")


def make_workspace(tmp_path: Path) -> Path:
    claude = tmp_path / ".claude"
    (claude / "agents").mkdir(parents=True)
    (claude / "skills" / "demo").mkdir(parents=True)
    (tmp_path / "docs" / "DECISIONS").mkdir(parents=True)
    (tmp_path / "backend" / "migrations" / "versions").mkdir(parents=True)
    (claude / "CLAUDE.md").write_text("# small\n", encoding="utf-8")
    (claude / "agents" / "worker.md").write_text(
        "---\nname: worker\ndescription: Use when work is needed.\ntools: Read\nmodel: haiku\n---\nbody\n",
        encoding="utf-8",
    )
    (claude / "skills" / "demo" / "SKILL.md").write_text(
        "---\nname: demo\ndescription: Use when a demo is wanted.\n---\nbody\n", encoding="utf-8"
    )
    (claude / "ROUTER.md").write_text(
        "| Task type | Read | Skill | Agent | Implement | Verify |\n| --- | --- | --- | --- | --- | --- |\n"
        "| Do it | `docs/a.md` | `demo` | `worker` | – | – |\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "a.md").write_text("[ok](b.md)\n", encoding="utf-8")
    (tmp_path / "docs" / "b.md").write_text("fine\n", encoding="utf-8")
    (tmp_path / "docs" / "IMPLEMENTATION_ROADMAP.md").write_text(
        "ADR 0001 0001\n", encoding="utf-8"
    )
    (tmp_path / "docs" / "DATABASE_DESIGN.md").write_text("0001\n", encoding="utf-8")
    (tmp_path / "docs" / "DECISIONS" / "0001-first.md").write_text(
        "- **Status:** Accepted\n", encoding="utf-8"
    )
    (tmp_path / "backend" / "migrations" / "versions" / "0001_x.py").write_text(
        "", encoding="utf-8"
    )
    (tmp_path / "README.md").write_text("hi\n", encoding="utf-8")
    return tmp_path


def test_clean_workspace_has_no_findings(tmp_path):
    report = check.run(make_workspace(tmp_path))
    assert report.errors == [] and report.warnings == []


def test_real_workspace_has_no_errors():
    assert check.run().errors == []


def test_broken_link_and_code_span_links(tmp_path):
    root = make_workspace(tmp_path)
    (root / "docs" / "a.md").write_text(
        "[bad](missing.md) and `[x](nowhere.md)`\n", encoding="utf-8"
    )
    errors = check.run(root).errors
    assert any("missing.md" in e for e in errors) and not any("nowhere.md" in e for e in errors)


def test_links_inside_code_fences_are_ignored(tmp_path):
    root = make_workspace(tmp_path)
    (root / "docs" / "a.md").write_text("```\n[x](gone.md)\n```\n", encoding="utf-8")
    assert check.run(root).errors == []


def test_unknown_agent_key_and_name_mismatch(tmp_path):
    root = make_workspace(tmp_path)
    (root / ".claude" / "agents" / "worker.md").write_text(
        "---\nname: other\ndescription: Use when x.\ntools: Read\ntoolz: Bash\n---\n",
        encoding="utf-8",
    )
    errors = check.run(root).errors
    assert any("unknown agent key 'toolz'" in e for e in errors) and any(
        "differs from the file name" in e for e in errors
    )


def test_skill_description_without_activation_context_warns(tmp_path):
    root = make_workspace(tmp_path)
    (root / ".claude" / "skills" / "demo" / "SKILL.md").write_text(
        "---\nname: demo\ndescription: Demonstrates things.\n---\n", encoding="utf-8"
    )
    assert any("Use when" in w for w in check.run(root).warnings)


def test_router_unknown_agent_skill_and_path(tmp_path):
    root = make_workspace(tmp_path)
    (root / ".claude" / "ROUTER.md").write_text(
        "| Task type | Read | Skill | Agent | Implement | Verify |\n| --- | --- | --- | --- | --- | --- |\n"
        "| Do it | `docs/nope.md` | `ghost` | `phantom` | – | – |\n",
        encoding="utf-8",
    )
    errors = " ".join(check.run(root).errors)
    assert (
        "docs/nope.md" in errors
        and "unknown skill 'ghost'" in errors
        and "unknown agent 'phantom'" in errors
    )


def test_always_loaded_budget(tmp_path):
    root = make_workspace(tmp_path)
    (root / ".claude" / "CLAUDE.md").write_text(
        "x" * (check.ALWAYS_LOADED_BUDGET + 1), encoding="utf-8"
    )
    assert any("budget" in e for e in check.run(root).errors)


def test_prose_constraint_without_enforcement_warns(tmp_path):
    root = make_workspace(tmp_path)
    (root / ".claude" / "agents" / "worker.md").write_text(
        "---\nname: worker\ndescription: Use when x.\ntools: Read, Bash\n---\nDo not commit.\n",
        encoding="utf-8",
    )
    assert any("git commit" in w for w in check.run(root).warnings)
    (root / ".claude" / "agents" / "worker.md").write_text(
        "---\nname: worker\ndescription: Use when x.\ntools: Read, Bash\ndisallowedTools: Bash(git commit:*)\n---\nDo not commit.\n",
        encoding="utf-8",
    )
    assert not any("git commit" in w for w in check.run(root).warnings)


def test_adr_drift(tmp_path):
    root = make_workspace(tmp_path)
    (root / "docs" / "DECISIONS" / "0003-third.md").write_text(
        "- **Status:** Accepted\n", encoding="utf-8"
    )
    assert any("0002" in w for w in check.run(root).warnings)
    (root / "docs" / "DECISIONS" / "0003-third.md").write_text(
        "- **Status:** Accepted\n0002 stays reserved\n", encoding="utf-8"
    )
    assert not any("no ADR 0002" in w for w in check.run(root).warnings)
    (root / "docs" / "DECISIONS" / "0001-again.md").write_text(
        "- **Status:** Accepted\n", encoding="utf-8"
    )
    assert any("duplicate" in e for e in check.run(root).errors)


def test_migration_not_documented_warns(tmp_path):
    root = make_workspace(tmp_path)
    (root / "backend" / "migrations" / "versions" / "0002_y.py").write_text("", encoding="utf-8")
    assert any("0002" in w for w in check.run(root).warnings)


@pytest.mark.parametrize(
    ("changes", "added", "expected"),
    [
        ([("A", "backend/migrations/versions/0014_x.py")], {}, "migration"),
        (
            [("M", "backend/pyproject.toml")],
            {"backend/pyproject.toml": ['"newlib>=1.0",']},
            "Dependency",
        ),
        ([("D", "backend/app/api/ai.py")], {}, "removed"),
        ([("M", ".claude/agents/implementer.md")], {}, "Governance"),
        ([("M", "backend/app/api/request_guard.py")], {}, "security"),
        (
            [("M", "backend/app/services/x.py")],
            {"backend/app/services/x.py": ["r = httpx.get(url)"]},
            "outbound",
        ),
    ],
)
def test_approval_triggers(changes, added, expected):
    reasons = approval.classify(changes, added)
    assert any(expected.lower() in r.lower() for r in reasons)


def test_approval_quiet_for_ordinary_change():
    assert (
        approval.classify(
            [("M", "backend/app/services/x.py")], {"backend/app/services/x.py": ["x = 1"]}
        )
        == []
    )
    assert approval.classify([("M", "backend/uv.lock")], {"backend/uv.lock": ['name = "a"']}) == []
