# ruff: noqa: E501  (test data and assertions are written one case per line)
"""Standards adoption, slice 1 (ADR 0020): stack detection, every recommendation rule (positive
and negative), template safety, folder-name and token rules. Pure functions over synthetic facts
unless a test needs a real folder; nothing here writes into a project folder."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app.errors import AppError
from app.services.repo_analyzer.review.rules import RULES
from app.services.standards_adoption import preview as pv
from app.services.standards_adoption import recommendations as R
from app.services.standards_adoption import stack as S
from app.services.standards_adoption import templates as TPL
from app.services.standards_adoption.safe_text import code, md, one_line
from app.services.standards_adoption.source import Snapshot
from tests import review_fixtures as rf


# ------------------------------------------------------------------ helpers
def manifest(path="pyproject.toml", deps=(), tools=(), scripts=()):
    return {
        "path": path, "type": "x", "dependencies": [{"name": d, "version": "", "dev": False} for d in deps],
        "tools": list(tools), "scripts": list(scripts),
    }  # fmt: skip


def facts(
    lang="Python",
    manifests=(),
    frameworks=(),
    tests=(3, ("tests",)),
    ci=("GitHub Actions",),
    **extra,
):
    base = {
        "languages": [{"language": lang, "files": 10, "bytes": 1000, "share_percent": 100.0}] if lang else [],
        "manifests": list(manifests), "frameworks": list(frameworks), "tools": [], "ci": list(ci),
        "tests": {"test_file_count": tests[0], "folders": list(tests[1])},
        "docs": {"readme": "README.md", "other_documents": [], "document_count": 0},
        "licence": {"file": "LICENSE", "type": "MIT"},
    }  # fmt: skip
    return {**base, **extra}


def finding(rule_id, category=None, effect=None, n=1):
    return {
        "rule_id": rule_id, "category": category or rule_id.split(".")[0], "severity": "medium",
        "effect": effect or RULES[rule_id][0], "occurrences": n,
        "evidence": [{"path": "a.py", "line": 1}] * n,
    }  # fmt: skip


GOOD_FILES = [
    "README.md",
    ".editorconfig",
    ".gitignore",
    "CONTRIBUTING.md",
    "src/a.py",
    "tests/test_a.py",
    "ruff.toml",
]


def recs_for(f=None, findings=(), files=GOOD_FILES):
    f = f if f is not None else facts(manifests=[manifest(tools=["ruff", "pytest"])])
    st = S.detect_stack(f, list(files))
    return {r["id"]: r for r in R.recommend(f, list(findings), list(files), st)}


# ------------------------------------------------------------------ stack detection
def test_python_uv_pytest_ruff_is_detected_with_uv_commands():
    f = facts(
        manifests=[manifest(tools=["uv", "ruff", "pytest"])], frameworks=["FastAPI", "pytest"]
    )
    st = S.detect_stack(f, ["uv.lock", "pyproject.toml"])
    assert (st["language"], st["package_manager"], st["test_runner"]) == ("Python", "uv", "pytest")
    assert (
        st["frameworks"] == ["FastAPI"]
        and "ruff" in st["lint_tools"]
        and "ruff" in st["format_tools"]
    )
    assert st["commands"]["test"] == "uv run pytest" and st["supported"]


def test_typescript_pnpm_vitest_eslint_prettier():
    f = facts(
        "TypeScript",
        [manifest("package.json", ["vitest", "eslint", "prettier", "react", "next"])],
        ["Next.js", "React"],
    )
    st = S.detect_stack(f, ["pnpm-lock.yaml", "package.json"])
    assert st["language"] == "TypeScript" and st["package_manager"] == "pnpm"
    assert st["test_runner"] == "Vitest" and st["frameworks"][0] == "Next.js"
    assert st["lint_tools"] == ["ESLint"] and st["format_tools"] == ["Prettier"]
    assert st["commands"]["test"] == "pnpm test"


def test_javascript_without_lock_file_still_names_npm():
    st = S.detect_stack(facts("JavaScript", [manifest("package.json", ["jest"])]), ["package.json"])
    assert st["package_manager"] == "npm" and st["test_runner"] == "Jest"


@pytest.mark.parametrize(
    ("lang", "file", "pm"),
    [
        ("Go", "go.mod", "Go modules"),
        ("Rust", "Cargo.toml", "Cargo"),
        ("Java", "pom.xml", "Maven"),
        ("Java", "build.gradle", "Gradle"),
    ],
)
def test_other_supported_stacks(lang, file, pm):
    st = S.detect_stack(facts(lang, tests=(2, ())), [file])
    assert st["language"] == lang and st["package_manager"] == pm and st["supported"]


def test_unsupported_language_gets_generic_guidance_and_says_so():
    st = S.detect_stack(facts("Ruby"), ["Gemfile"])
    assert not st["supported"] and "generic" in st["note"]
    assert st["commands"]["test"] == "the project's own test command"


def test_no_code_means_no_language():
    st = S.detect_stack(facts(None), ["notes.md"])
    assert st["language"] is None and st["note"] is None and st["test_runner"] is None


def test_style_languages_never_count_as_the_primary_language():
    f = facts()
    f["languages"] = [
        {"language": "HTML", "files": 9, "bytes": 9, "share_percent": 90},
        {"language": "Go", "files": 1, "bytes": 1, "share_percent": 10},
    ]
    assert S.primary_language(f) == "Go"


def test_existing_conventions_are_listed():
    f = facts(manifests=[manifest(tools=["ruff"])], ci=["GitHub Actions"])
    f["tools"] = ["Make", "pre-commit"]
    items = {
        i["id"]: i for i in S.detect_conventions(f, GOOD_FILES + ["CLAUDE.md", ".claude/CLAUDE.md"])
    }
    for key in (
        "readme",
        "contributing",
        "licence",
        "editorconfig",
        "gitignore",
        "ci",
        "tests",
        "lint:ruff",
        "tool:Make",
        "agent_files",
    ):
        assert key in items, key
    assert "CLAUDE.md" in items["agent_files"]["detail"]


# ------------------------------------------------------------------ recommendation rules
def test_a_complete_project_gets_no_recommendations():
    assert recs_for() == {}


def test_every_recommendation_is_well_formed_and_cites_registered_rules():
    everything = [
        "quality.no_tests", "operations.no_ci", "operations.no_readme", "security.env_file_present",
        "security.secret_pattern", "dependencies.no_lock_file", "operations.no_licence",
        "architecture.import_cycle", "quality.very_long_function", "architecture.god_file",
        "agent_setup.broken_link",
    ]  # fmt: skip
    f = facts(manifests=[], tests=(0, ()), ci=())
    files = ["a.py", "b.py", "c.py", "d.py"]
    got = recs_for(f, [finding(r) for r in everything], files)
    assert set(got) == set(R.PLAN_ORDER) - {
        "std.test_naming"
    }  # shown instead of the baseline only when tests exist
    for r in got.values():
        assert (
            r["effort"] in R.EFFORTS
            and r["risk"] in R.RISKS
            and isinstance(r["default_selected"], bool)
        )
        assert set(r["finding_rule_ids"]) <= set(RULES)
        assert (
            r["plan_step"]["action"]
            and r["plan_step"]["verify"]
            and r["plan_step"]["commit_message"]
        )
        assert r["title"] and r["reason"] and r["phase"] in R.PHASES
    assert [
        r["id"]
        for r in R.recommend(f, [finding(x) for x in everything], files, S.detect_stack(f, files))
    ] == [i for i in R.PLAN_ORDER if i != "std.test_naming"]


def test_tests_baseline_positive_and_negative():
    assert "std.tests_baseline" in recs_for(
        facts(tests=(0, ()), manifests=[manifest(tools=["ruff"])]), [finding("quality.no_tests")]
    )
    assert "std.tests_baseline" not in recs_for()
    assert "std.tests_baseline" not in recs_for(facts(None, tests=(0, ())))  # no code, no gap


def test_test_naming_positive_negative():
    assert "std.test_naming" in recs_for(findings=[finding("quality.low_test_naming_coverage")])
    assert "std.test_naming" not in recs_for()
    assert (
        "std.test_naming"
        not in recs_for(  # a project with no tests at all gets the baseline instead
            facts(tests=(0, ()), manifests=[manifest(tools=["ruff"])]),
            [finding("quality.low_test_naming_coverage")],
        )
    )


def test_lint_format_positive_and_negative():
    bare = facts(manifests=[manifest(tools=["pytest"])])
    assert "std.lint_format" in recs_for(bare, files=["README.md"])
    only_lint = facts(manifests=[manifest(tools=["pytest"])])
    got = recs_for(only_lint, files=["README.md", ".flake8"])
    assert (
        "a formatter" in got["std.lint_format"]["title"]
        and "a linter" not in got["std.lint_format"]["title"]
    )
    assert "std.lint_format" not in recs_for()
    assert "std.lint_format" not in recs_for(
        facts("Ruby"), files=["Gemfile"]
    )  # unsupported: no invented tooling


@pytest.mark.parametrize(
    ("rec", "missing"),
    [
        ("std.editorconfig", ".editorconfig"),
        ("std.gitignore", ".gitignore"),
        ("std.contributing", "CONTRIBUTING.md"),
    ],
)
def test_simple_file_gaps(rec, missing):
    assert rec not in recs_for()
    assert rec in recs_for(files=[f for f in GOOD_FILES if f != missing])


def test_ci_positive_and_negative():
    assert "std.ci" in recs_for(
        facts(ci=(), manifests=[manifest(tools=["ruff"])]), [finding("operations.no_ci")]
    )
    assert "std.ci" in recs_for(
        facts(ci=(), manifests=[manifest(tools=["ruff"])])
    )  # facts alone are enough
    assert "std.ci" not in recs_for()


def test_readme_positive_and_negative():
    assert "std.readme" in recs_for(findings=[finding("operations.no_readme")])
    assert "std.readme" in recs_for(findings=[finding("operations.thin_readme")])
    assert "std.readme" not in recs_for()


def test_secret_file_names_are_advice_only_and_not_a_file_change():
    r = recs_for(findings=[finding("security.env_file_present")])[
        "std.remove_committed_secret_files"
    ]
    assert (
        r["advice_only"] and r["phase"] == "owner" and "must not delete" in r["plan_step"]["action"]
    )
    assert "std.remove_committed_secret_files" not in recs_for()


def test_rotate_secrets_positive_and_negative():
    for rule in (
        "security.secret_pattern",
        "agent_setup.secret_in_agent_config",
        "agent_setup.mcp_plaintext_secret",
    ):
        assert recs_for(findings=[finding(rule)])["std.rotate_exposed_secrets"]["advice_only"]
    assert "std.rotate_exposed_secrets" not in recs_for(findings=[finding("security.eval_exec")])


def test_pin_dependencies_positive_and_negative():
    for rule in (
        "dependencies.no_lock_file",
        "dependencies.wildcard_version",
        "dependencies.unconstrained_version",
    ):
        assert "std.pin_dependencies" in recs_for(findings=[finding(rule)])
    assert "std.pin_dependencies" not in recs_for(findings=[finding("quality.todo_markers")])


def test_licence_is_an_owner_decision_never_default():
    r = recs_for(findings=[finding("operations.no_licence")])["std.add_licence"]
    assert r["advice_only"] and not r["default_selected"]
    assert "std.add_licence" not in recs_for()


def test_agent_setup_needs_a_defect_or_policy_finding():
    assert "std.fix_agent_setup" in recs_for(findings=[finding("agent_setup.broken_link")])
    assert "std.fix_agent_setup" in recs_for(findings=[finding("agent_setup.permission_wildcard")])
    assert "std.fix_agent_setup" not in recs_for(
        findings=[finding("agent_setup.no_instruction_file")]
    )  # advice only


@pytest.mark.parametrize(
    ("rec", "rules"),
    [
        ("std.break_import_cycles", ["architecture.import_cycle"]),
        ("std.split_long_functions", ["quality.very_long_function"]),
        ("std.split_long_functions", ["quality.very_complex_function"]),
        ("std.split_large_files", ["architecture.god_file"]),
        ("std.split_large_files", ["architecture.god_class"]),
        ("std.split_large_files", ["quality.large_file"]),
    ],
)
def test_structure_rules_follow_their_findings_and_are_never_default(rec, rules):
    got = recs_for(findings=[finding(r) for r in rules])
    assert not got[rec]["default_selected"] and got[rec]["phase"] == "structure"
    assert rec not in recs_for(
        findings=[finding("quality.long_function")]
    )  # the milder rule is not enough


def test_layout_rule_by_stack():
    py = [
        "a.py",
        "b.py",
        "c.py",
        "README.md",
        ".editorconfig",
        ".gitignore",
        "CONTRIBUTING.md",
        "ruff.toml",
    ]
    assert "std.standard_layout" in recs_for(files=py)
    assert "std.standard_layout" not in recs_for(files=py + ["src/x.py"])
    assert "std.standard_layout" not in recs_for(
        files=py[:2] + py[3:]
    )  # only two modules at the root
    ts = [f"f{i}.ts" for i in range(5)] + [
        "README.md",
        ".editorconfig",
        ".gitignore",
        "CONTRIBUTING.md",
        ".prettierrc",
        "eslint.config.js",
    ]
    f = facts("TypeScript", [manifest("package.json", ["eslint", "prettier", "vitest"])])
    assert "std.standard_layout" in recs_for(f, files=ts)
    assert "std.standard_layout" not in recs_for(f, files=ts + ["src/x.ts"])
    assert not recs_for(f, files=ts)["std.standard_layout"]["default_selected"]
    assert recs_for(f, files=ts)["std.standard_layout"]["risk"] == "high"
    java = [
        "A.java",
        "B.java",
        "C.java",
        "README.md",
        ".editorconfig",
        ".gitignore",
        "CONTRIBUTING.md",
    ]
    assert "std.standard_layout" in recs_for(
        facts("Java", [manifest("pom.xml", ["junit"])]), files=java
    )
    assert "std.standard_layout" not in recs_for(facts("Java"), files=["src/main/java/A.java"] * 3)


def test_default_selection_is_cheap_hygiene_only():
    got = recs_for(
        facts(manifests=[], tests=(0, ()), ci=()),
        [finding(r) for r in ("security.secret_pattern", "architecture.god_file")],
        ["a.py"],
    )
    defaults = {i for i, r in got.items() if r["default_selected"]}
    assert "std.split_large_files" not in defaults and "std.standard_layout" not in defaults
    assert {"std.tests_baseline", "std.rotate_exposed_secrets"} <= defaults


# ------------------------------------------------------------------ safe text
HOSTILE = "evil`\n# Heading\r\n[click](javascript:alert(1)) <script>alert(1)</script> ‮​|x|\x00 ![i](http://x) @owner"


def test_md_removes_lines_markup_links_html_and_invisible_characters():
    out = md(HOSTILE)
    assert "\n" not in out and "\r" not in out and "\x00" not in out
    assert "‮" not in out and "​" not in out
    for raw in ("[click]", "<script>", "![", "`", "|x|"):
        assert raw not in out.replace("\\" + raw[:1], "")  # every special is escaped, not raw
    assert "\\[click\\]" in out and "\\<script\\>" in out and "\\@owner" in out


def test_a_pipe_cannot_split_a_table_cell():
    assert "|" not in code("a|b") and "|" not in md("a|b").replace("\\|", "")


def test_code_span_cannot_be_closed_by_the_value():
    out = code("a`b`c\nd")
    assert out == "`a'b'c d`" and out.count("`") == 2
    assert code("") == "`(unnamed)`"


def test_one_line_is_cut_to_the_limit():
    assert len(one_line("x" * 1000, 50)) == 50


# ------------------------------------------------------------------ folder name
@pytest.fixture
def folder():
    root = rf.build(git=False)
    yield root
    rf.remove(root)


def test_default_name_is_accepted_in_a_clean_folder(folder):
    assert pv.folder_name_problem(folder, "engineering-standards") is None
    assert pv.folder_name_problem(folder, "Team_Standards.v2") is None


@pytest.mark.parametrize(
    "name",
    ["", "..", ".", "../x", "a/b", "a\\b", "/etc", ".git", ".hidden", "x" * 65, "a b", "a\x00b", "a\nb", "con", "node_modules", "src",
     "secrets", "name.", "a..b", "é", " lead", "tab\t", "~", "$(id)", "a;b", "*", "ok name"],
)  # fmt: skip
def test_hostile_or_unsafe_folder_names_are_refused(folder, name):
    assert pv.folder_name_problem(folder, name) is not None


def test_existing_names_are_refused_even_with_another_letter_case(folder):
    assert pv.folder_name_problem(folder, "app") is not None
    assert pv.folder_name_problem(folder, "APP") is not None
    assert pv.folder_name_problem(folder, "README.md") is not None


def test_an_existing_symlink_name_is_refused(folder):
    os.symlink("/nonexistent-target", folder / "linked-standards")
    assert pv.folder_name_problem(folder, "linked-standards") is not None


def test_pointer_files_count_as_present_when_they_are_links_or_other_case(folder):
    assert pv.pointer_status(folder) == {"CLAUDE.md": False, "AGENTS.md": False}
    os.symlink("/nonexistent-target", folder / "CLAUDE.md")
    (folder / "agents.md").write_text("x")
    assert pv.pointer_status(folder) == {"CLAUDE.md": True, "AGENTS.md": True}


# ------------------------------------------------------------------ token
def test_token_is_bound_to_source_folder_name_content_and_expiry(folder):
    t = pv.make_token("project:1", folder, "engineering-standards", "h1", now=1000)["token"]
    ok = dict(
        token=t, source_key="project:1", root=folder, folder="engineering-standards", chash="h1"
    )
    assert pv.verify_token(**ok, now=1100)
    assert not pv.verify_token(**{**ok, "source_key": "project:2"}, now=1100)
    assert not pv.verify_token(**{**ok, "folder": "other"}, now=1100)
    assert not pv.verify_token(**{**ok, "chash": "h2"}, now=1100)
    assert not pv.verify_token(**{**ok, "root": folder.parent}, now=1100)
    assert not pv.verify_token(**ok, now=1000 + pv.TOKEN_SECONDS + 1)


@pytest.mark.parametrize("bad", ["", "x", "a.b", "....", "e30.AAAA", "\x00.\x00", "a" * 5000])
def test_garbage_tokens_never_verify_or_raise(folder, bad):
    assert not pv.verify_token(bad, "project:1", folder, "f", "h")


def test_a_token_signed_with_another_secret_is_refused(folder, monkeypatch):
    t = pv.make_token("project:1", folder, "f", "h")["token"]
    monkeypatch.setattr(pv, "_SECRET", b"another secret")
    assert not pv.verify_token(t, "project:1", folder, "f", "h")


def test_tampered_payload_is_refused(folder):
    t = pv.make_token("project:1", folder, "f", "h")["token"]
    payload, sig = t.split(".")
    forged = pv._b64(
        json.dumps({"s": "project:1", "f": "f", "h": "h", "r": "x", "x": 9**12}).encode()
    )
    assert not pv.verify_token(f"{forged}.{sig}", "project:1", folder, "f", "h")
    assert payload != forged


# ------------------------------------------------------------------ preview from a real folder
def snapshot(root: Path, f=None, findings=(), files=None, graph_ready=True) -> Snapshot:
    f = f or facts(manifests=[manifest(tools=["ruff", "pytest"])])
    names = (
        files
        if files is not None
        else [
            str(p.relative_to(root))
            for p in root.rglob("*")
            if p.is_file() and ".git" not in p.parts
        ]
    )
    review = {
        "version": 1,
        "generated_at": "2026-12-07T10:00:00+00:00",
        "summary": {"total": len(findings)},
        "findings": list(findings),
        "limitations": ["x"],
    }
    return Snapshot("project", "p1", "demo", root, f, review, names, graph_ready=graph_ready)


def test_preview_has_the_nine_files_and_correct_hashes(folder):
    p = pv.build_preview(snapshot(folder), [], None, [], ["claude_code"])
    names = [f["path"] for f in p["files"]]
    assert names == [
        f"engineering-standards/{n}" for n in TPL.KIT_FILES if n != "manifest.json"
    ] + ["engineering-standards/manifest.json"]
    import hashlib

    for f in p["files"]:
        assert f["sha256"] == hashlib.sha256(f["text"].encode()).hexdigest() and f["size"] == len(
            f["text"].encode()
        )
    mf = json.loads(p["files"][-1]["text"])
    listed = {e["path"]: e["sha256"] for e in mf["files"]}
    assert set(listed) == {f["path"] for f in p["files"][:-1]}
    assert all(listed[f["path"]] == f["sha256"] for f in p["files"][:-1])
    assert p["writes_nothing"] and p["total_bytes"] <= pv.MAX_TOTAL_BYTES
    assert pv.verify_token(
        p["confirmation"]["token"],
        "project:p1",
        folder,
        "engineering-standards",
        p["confirmation"]["content_hash"],
    )
    assert p["confirmation"]["content_hash"] == pv.content_hash(p["files"])


def test_preview_is_deterministic_for_the_same_review(folder):
    a = pv.build_preview(snapshot(folder), [], None, [], ["generic"])
    b = pv.build_preview(snapshot(folder), [], None, [], ["generic"])
    assert a["confirmation"]["content_hash"] == b["confirmation"]["content_hash"]


def test_pointer_files_are_offered_only_when_absent_and_only_for_chosen_targets(folder):
    p = pv.build_preview(
        snapshot(folder), [], None, ["CLAUDE.md", "AGENTS.md"], ["claude_code", "generic"]
    )
    assert {f["path"] for f in p["files"] if f["kind"] == "pointer"} == {"CLAUDE.md", "AGENTS.md"}
    ptr = next(f for f in p["files"] if f["path"] == "CLAUDE.md")["text"]
    assert "engineering-standards/AGENT_INSTRUCTIONS.md" in ptr
    (folder / "CLAUDE.md").write_text("mine")
    p = pv.build_preview(snapshot(folder), [], None, ["CLAUDE.md"], ["claude_code"])
    assert not [f for f in p["files"] if f["kind"] == "pointer"]
    assert any("already exists" in w for w in p["warnings"])
    with pytest.raises(AppError) as e:  # AGENTS.md was not offered for the chosen targets
        pv.build_preview(snapshot(folder), [], None, ["AGENTS.md"], ["claude_code"])
    assert e.value.status_code == 422


def test_unknown_selection_and_bad_folder_name_are_422(folder):
    with pytest.raises(AppError) as e:
        pv.build_preview(snapshot(folder), ["std.not_a_rule"], None, [], ["generic"])
    assert e.value.status_code == 422
    with pytest.raises(AppError) as e:
        pv.build_preview(snapshot(folder), [], "../escape", [], ["generic"])
    assert e.value.status_code == 422 and e.value.details[0]["field"] == "folder_name"
    with pytest.raises(AppError):
        pv.build_preview(snapshot(folder), [], "app", [], ["generic"])


def test_selected_recommendations_appear_in_plan_in_phase_order(folder):
    f = facts(manifests=[], tests=(0, ()), ci=())
    findings = [finding("security.secret_pattern"), finding("architecture.god_file")]
    snap = snapshot(folder, f, findings, files=["a.py"])
    p = pv.build_preview(
        snap,
        ["std.split_large_files", "std.rotate_exposed_secrets", "std.tests_baseline"],
        None,
        [],
        ["generic"],
    )
    plan = next(x for x in p["files"] if x["path"].endswith("adoption-plan.md"))["text"]
    order = [
        plan.index(t) for t in ("Rotate secrets", "Add a test baseline", "Split very large files")
    ]
    assert (
        order == sorted(order)
        and "(Owner action)" in plan
        and "Step 1: Confirm the starting point" in plan
    )
    assert "Add .editorconfig" not in plan  # unselected recommendations are not in the plan


def test_empty_selection_warns_and_high_risk_warns(folder):
    p = pv.build_preview(snapshot(folder), [], None, [], ["generic"])
    assert any("No recommendations are selected" in w for w in p["warnings"])
    files = ["a.py", "b.py", "c.py"]
    p = pv.build_preview(
        snapshot(folder, files=files, f=facts(manifests=[manifest(tools=["ruff"])])),
        ["std.standard_layout"],
        None,
        [],
        ["generic"],
    )
    assert any("high risk" in w for w in p["warnings"])


# ------------------------------------------------------------------ template safety
def test_hostile_project_names_cannot_inject_markup_into_documents(folder):
    nasty = [
        "<script>alert(1)</script>/x.py",
        "a`b\n# Injected heading/y.py",
        "[l](javascript:alert(1))/z.py",
        "ok/fine.py",
    ]
    p = pv.build_preview(snapshot(folder, files=nasty), [], None, [], ["generic"])
    docs = {f["path"].split("/")[-1]: f["text"] for f in p["files"]}
    target = docs["target-structure.md"]
    for line in target.splitlines():
        if "<script" in line or "javascript:" in line:
            assert line.startswith("| `") and line.count("`") == 2, line  # only inside a code span
    assert "\n# Injected heading" not in target
    assert "|" not in "".join(
        line.split("|")[1] for line in target.splitlines() if line.startswith("| `")
    )
    for name, text in docs.items():
        if name.endswith(".md"):
            if (
                name != "target-structure.md"
            ):  # that one shows names, only inside code spans (checked above)
                assert "<script" not in text.lower() and "](javascript:" not in text, name
            assert "‮" not in text


def test_label_is_escaped_in_the_readme(folder):
    snap = snapshot(folder)
    snap.label = "x\n# Heading [a](b) <i>"
    text = next(
        f["text"]
        for f in pv.build_preview(snap, [], None, [], ["generic"])["files"]
        if f["path"].endswith("README.md")
    )
    assert "\n# Heading" not in text and "<i>" not in text and "[a](b)" not in text


def test_baseline_contains_only_rule_severity_category_path_and_line():
    f = {
        "rule_id": "security.secret_pattern", "severity": "high", "category": "security",
        "title": "SECRET_TITLE_MARKER", "explanation": "SECRET_VALUE_MARKER", "recommendation": "R_MARKER",
        "evidence": [{"path": "a.py", "line": 3, "text": "BODY_MARKER"}],
    }  # fmt: skip
    text = TPL.baseline({"findings": [f], "review": {"version": 1, "summary": {}}})
    data = json.loads(text)
    assert data["rows"] == [
        {
            "rule_id": "security.secret_pattern",
            "severity": "high",
            "category": "security",
            "path": "a.py",
            "line": 3,
        }
    ]
    for marker in ("MARKER", "title", "explanation"):
        assert marker not in text.replace('"rows_truncated"', "")


def test_baseline_is_capped_and_total_size_stays_in_the_limit(folder):
    many = [
        {"rule_id": "quality.large_file", "severity": "low", "category": "quality", "evidence": [{"path": "p" * 500 + str(i), "line": i} for i in range(25)]}
        for i in range(300)
    ]  # fmt: skip
    p = pv.build_preview(snapshot(folder, findings=many), [], None, [], ["generic"])
    base = json.loads(
        next(f["text"] for f in p["files"] if f["path"].endswith("review-baseline.json"))
    )
    assert base["rows_truncated"] and 0 < len(base["rows"]) < 7500
    assert len(json.dumps(base, indent=2)) <= TPL.BASELINE_MAX_BYTES + 4000
    assert all(len(r["path"]) <= TPL.BASELINE_PATH_MAX for r in base["rows"])
    assert p["total_bytes"] <= pv.MAX_TOTAL_BYTES


def test_an_oversized_preview_is_refused_not_truncated(folder, monkeypatch):
    monkeypatch.setattr(pv, "MAX_TOTAL_BYTES", 1000)
    with pytest.raises(AppError) as e:
        pv.build_preview(snapshot(folder), [], None, [], ["generic"])
    assert e.value.code == "preview_too_large"


def test_a_real_review_leaks_no_secret_or_code_into_any_generated_file(db_session, folder):
    from app.services.standards_adoption import source

    # a real review of the fixture repository, which holds secrets and code bodies
    snap = source.load(db_session, "folder", _register(db_session, folder), refresh=True)
    p = pv.build_preview(
        snap,
        [r["id"] for r in pv.recommend_view(snap, ["generic"])["recommendations"]],
        None,
        ["AGENTS.md"],
        ["generic"],
    )
    blob = "\n".join(f["text"] for f in p["files"])
    for marker in rf.ALL_MARKERS:
        assert marker not in blob, marker
    assert "security.secret_pattern" in blob  # the location of the finding is kept
    assert p["total_bytes"] <= pv.MAX_TOTAL_BYTES


def _register(db, folder):
    from app.models import DocumentRoot

    row = DocumentRoot(name="Fixture", path=str(folder.resolve()))
    db.add(row)
    db.commit()
    return row.id


@pytest.fixture
def db_session():
    from app.db import SessionLocal

    with SessionLocal() as s:
        yield s


def test_the_generated_check_script_runs_read_only_and_reports_changes(tmp_path, folder):
    p = pv.build_preview(snapshot(folder), [], None, [], ["generic"])
    target = tmp_path / "proj"
    for f in p["files"]:  # written under pytest's own temporary folder, never into a project
        path = target / f["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f["text"])
    script = target / "engineering-standards" / "check_standards.py"
    before = {x.name: x.read_bytes() for x in script.parent.iterdir()}
    run = subprocess.run(
        [sys.executable, "-I", str(script)], capture_output=True, text=True, timeout=30, check=False
    )
    assert run.returncode == 0 and "OK" in run.stdout and "PROBLEM" not in run.stdout
    (script.parent / "README.md").write_text("edited")
    run = subprocess.run(
        [sys.executable, "-I", str(script), "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    data = json.loads(run.stdout)
    assert data["ok"] and any("Changed since it was added" in x for x in data["info"])
    (script.parent / "collaboration.md").unlink()
    run = subprocess.run(
        [sys.executable, "-I", str(script)], capture_output=True, text=True, timeout=30, check=False
    )
    assert run.returncode == 1 and "Missing file: collaboration.md" in run.stdout
    after = {
        x.name: x.read_bytes()
        for x in script.parent.iterdir()
        if x.name not in ("README.md", "collaboration.md")
    }
    assert all(before[n] == b for n, b in after.items())  # the check changed nothing
    assert time.monotonic() > 0
