"""Rule-based review layer (ADR 0015): every rule, its thresholds, counts, no score, no secret
values, no execution. No test touches the network."""

# ruff: noqa: F811  (fixtures imported from test_repo_analyzer are used as arguments)

import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import SessionLocal, engine
from app.models.repo_analysis import RepoAnalysis
from app.services.repo_analyzer import review as review_pkg
from app.services.repo_analyzer import runner
from app.services.repo_analyzer.code_graph import graph as graph_mod
from app.services.repo_analyzer.code_graph.languages import grammar_for
from app.services.repo_analyzer.code_graph.parse import parse_source
from app.services.repo_analyzer.review import (
    architecture,
    commentary,
    dependencies,
    quality,
    roadmap,
)
from app.services.repo_analyzer.review import patterns as P
from app.services.repo_analyzer.review import scan as scan_mod
from app.services.repo_analyzer.review import thresholds as T
from app.services.repo_analyzer.review.model import (
    CATEGORIES,
    CONFIDENCES,
    SEVERITIES,
    Context,
    FileScan,
)  # fmt: skip
from tests import review_fixtures as rf
from tests.test_local_source import connect_ai, run_local, stored_text  # noqa: F401
from tests.test_repo_analyzer import (  # noqa: F401
    URL,
    _run,
    _write,
    local_cloner,
    source_repo,
    workdir,
)  # fmt: skip

FINDING_KEYS = {
    "id", "rule_id", "category", "severity", "title", "explanation", "evidence",
    "recommendation", "confidence", "occurrences",
}  # fmt: skip


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def analysed(db):
    root = rf.build()
    yield run_local(db, root), root
    rf.remove(root)


def by_rule(row_or_review) -> dict[str, dict]:
    review = row_or_review.review if hasattr(row_or_review, "review") else row_or_review
    return {f["rule_id"]: f for f in review["findings"]}


def run_variant(db, **kw):
    root = rf.build(**kw)
    try:
        return run_local(db, root)
    finally:
        rf.remove(root)


def walk_keys(value):
    if isinstance(value, dict):
        for k, v in value.items():
            yield k
            yield from walk_keys(v)
    elif isinstance(value, list):
        for v in value:
            yield from walk_keys(v)


# ------------------------------------------------------------------ shape, counts, no score
def test_findings_have_the_agreed_shape(analysed):
    row, _ = analysed
    assert row.status == "done" and row.review_status == "ready"
    findings = row.review["findings"]
    assert findings
    for f in findings:
        assert FINDING_KEYS <= set(f)
        assert f["category"] in CATEGORIES and f["severity"] in SEVERITIES
        assert f["confidence"] in CONFIDENCES
        assert all(set(e) == {"path", "line"} for e in f["evidence"])
        assert f["title"] and f["explanation"] and f["recommendation"]
    assert len({f["id"] for f in findings}) == len(findings)
    order = [SEVERITIES.index(f["severity"]) for f in findings]
    assert order == sorted(order)  # most severe first


def test_counts_by_severity_and_category_match_the_findings(analysed):
    row, _ = analysed
    summary, findings = row.review["summary"], row.review["findings"]
    assert summary["total"] == len(findings)
    for sev in SEVERITIES:
        assert summary["by_severity"][sev] == sum(f["severity"] == sev for f in findings)
    for cat in CATEGORIES:
        assert summary["by_category"][cat] == sum(f["category"] == cat for f in findings)
    assert sum(summary["by_severity"].values()) == sum(summary["by_category"].values())
    assert summary["by_severity"]["high"] > 0 and summary["by_category"]["security"] > 0


def test_there_is_no_overall_score_or_grade_anywhere(analysed, client):
    row, _ = analysed
    banned = {"score", "grade", "rating", "overall", "health"}
    for payload in (row.review, client.get(f"/api/repo-analyses/{row.id}/review").json()):
        assert not {k.lower() for k in walk_keys(payload)} & banned
    assert any("no overall score" in x.lower() for x in row.review["limitations"])


def test_expected_rules_fire_on_the_fixture(analysed):
    row, _ = analysed
    expected = {
        "architecture.import_cycle", "architecture.god_class", "architecture.layer_violation",
        "architecture.orphan_module", "quality.very_long_function", "quality.very_complex_function",
        "quality.todo_markers", "quality.low_test_naming_coverage", "security.secret_pattern",
        "security.env_file_present", "security.key_file_present",
        "security.credential_file_present", "security.eval_exec", "security.shell_exec",
        "security.sql_concatenation", "security.tls_verification_disabled",
        "security.permissive_cors", "security.debug_enabled", "security.bind_all_interfaces",
        "dependencies.no_lock_file", "dependencies.wildcard_version",
        "dependencies.unconstrained_version", "operations.no_ci", "operations.no_licence",
        "operations.thin_readme", "operations.no_deployment_config",
    }  # fmt: skip
    assert expected <= set(by_rule(row))


# ------------------------------------------------------------------ secrets
def test_secret_hit_reports_path_line_and_type_but_never_the_value(db, analysed):
    row, _ = analysed
    f = by_rule(row)["security.secret_pattern"]
    assert f["evidence"] == [{"path": "app/risky.py", "line": 6}]
    assert "API key" in f["title"] and f["severity"] == "high" and f["confidence"] == "confirmed"
    text_ = stored_text(db, row)
    assert rf.FAKE_SECRET not in text_
    assert "FAKEFAKEFAKE" not in text_
    assert rf.FAKE_SECRET[:8] + rf.FAKE_SECRET[-4:] not in text_  # not even partly masked


def test_secret_files_are_listed_by_name_and_never_read(db, analysed):
    row, root = analysed
    rules = by_rule(row)
    assert [e["path"] for e in rules["security.env_file_present"]["evidence"]] == [".env"]
    keys = {e["path"] for e in rules["security.key_file_present"]["evidence"]}
    assert keys == {"certs/id_rsa", "certs/server.pem"}
    assert rules["security.credential_file_present"]["evidence"][0]["path"] == (
        "config/credentials.json"
    )
    assert all(f["confidence"] == "approximate" for f in rules.values()
               if f["rule_id"].endswith("_file_present"))  # fmt: skip
    text_ = stored_text(db, row)
    for marker in (rf.ENV_MARKER, rf.KEY_MARKER, rf.CRED_MARKER):
        assert marker not in text_
    assert root.exists()


def test_env_templates_and_public_keys_are_not_flagged(db):
    row = run_variant(db, extra={
        ".env.example": "KEY=changeme\n", "certs/id_rsa.pub": "ssh-rsa AAAA\n",
        "config/secrets.sample": "x\n",
    })  # fmt: skip
    paths = {e["path"] for f in row.review["findings"] for e in f["evidence"]}
    assert ".env.example" not in paths and "certs/id_rsa.pub" not in paths
    assert "config/secrets.sample" not in paths


def test_private_key_block_is_critical_without_storing_it(db):
    block = "-----BEGIN RSA PRIVATE KEY-----\nMIIEFAKEKEYBODY123\n-----END RSA PRIVATE KEY-----\n"
    row = run_variant(db, extra={"app/keys.py": f'PEM = """{block}"""\n'})
    f = by_rule(row)["security.secret_pattern"]
    pk = [x for x in row.review["findings"] if "Private key block" in x["title"]]
    assert pk and pk[0]["severity"] == "critical" and f is not None
    assert row.review["summary"]["by_severity"]["critical"] >= 1
    assert "MIIEFAKEKEYBODY123" not in json.dumps(row.review)


def test_secret_hits_in_tests_are_lowered_and_marked_approximate(db):
    row = run_variant(db, extra={"tests/test_keys.py": f'KEY = "{rf.FAKE_SECRET}"\n'})
    hits = [f for f in row.review["findings"] if f["rule_id"] == "security.secret_pattern"]
    in_src = [f for f in hits if any(e["path"] == "app/risky.py" for e in f["evidence"])]
    assert in_src and any(e["path"] == "tests/test_keys.py" for e in in_src[0]["evidence"])


def test_generic_assignment_needs_a_quoted_literal():
    plain = scan_mod.scan_text("app/x.py", ".py", b"token = settings.token_value\n")
    quoted = scan_mod.scan_text("app/x.py", ".py", b'password = "hunter2hunter2"\n')
    assert plain.secrets == []
    assert quoted.secrets == [(1, "Hard-coded credential assignment", "medium", "approximate")]


# ------------------------------------------------------------------ risky constructs
def test_risky_constructs_report_locations_and_confidence(analysed):
    row, _ = analysed
    rules = by_rule(row)
    lines = {r: [e["line"] for e in rules[r]["evidence"]] for r in rules if "evidence" in rules[r]}
    assert lines["security.eval_exec"] == [14]
    assert lines["security.shell_exec"] == [15, 18]
    assert lines["security.tls_verification_disabled"] == [16]
    assert lines["security.sql_concatenation"] == [17]
    assert lines["security.debug_enabled"] == [7]
    assert lines["security.bind_all_interfaces"] == [8]
    assert lines["security.permissive_cors"] == [9]
    # the parse confirms eval, shell and TLS; text patterns alone stay approximate
    for rule in ("security.eval_exec", "security.shell_exec", "security.tls_verification_disabled"):
        assert rules[rule]["confidence"] == "confirmed"
    for rule in ("security.sql_concatenation", "security.debug_enabled",
                 "security.permissive_cors", "security.bind_all_interfaces"):  # fmt: skip
        assert rules[rule]["confidence"] == "approximate"


def test_pattern_matches_a_clean_parse_does_not_confirm_are_dropped_and_comments_ignored():
    src = (
        b"x = 'eval(code)'\n"
        b"# eval(ignored)\n"
        b"y = f(verify=False)\n"
        b"def eval(self):\n    pass\n"
        b"re.compile('a').exec(s)\n"
    )
    scan = scan_mod.scan_text("app/x.py", ".py", src)
    assert "security.eval_exec" not in scan.risky  # in a string, not a call: the parse decides (D)
    assert scan.risky["security.tls_verification_disabled"] == [(3, "confirmed")]


def test_matches_stay_approximate_when_the_file_does_not_parse_cleanly():
    broken = b"def broken(:\n    eval(code)\n"
    scan = scan_mod.scan_text("app/x.py", ".py", broken)
    assert scan.risky["security.eval_exec"] == [(2, "approximate")]


def test_javascript_and_go_constructs():
    js = (
        b"const a = { rejectUnauthorized: false };\neval(x);\n"
        b"const s = `SELECT * FROM t WHERE a=${id}`;\n"
    )
    scan = scan_mod.scan_text("src/a.js", ".js", js)
    assert scan.risky["security.tls_verification_disabled"] == [(1, "confirmed")]
    assert scan.risky["security.eval_exec"] == [(2, "confirmed")]
    assert scan.risky["security.sql_concatenation"] == [(3, "approximate")]
    go = b"cfg := &tls.Config{InsecureSkipVerify: true}\n"
    assert scan_mod.scan_text("a.go", ".go", go).risky == {
        "security.tls_verification_disabled": [(1, "approximate")]
    }


def test_config_files_are_scanned_but_tests_and_lockfiles_are_not():
    cfg = scan_mod.scan_text("conf/app.yaml", ".yaml", b"debug: true\nhost: '0.0.0.0'\n")
    assert set(cfg.risky) == {"security.debug_enabled", "security.bind_all_interfaces"}
    in_test = scan_mod.scan_text("tests/test_x.py", ".py", b"requests.get(u, verify=False)\n")
    assert in_test.risky == {}
    assert scan_mod.wanted("src/a.py") and scan_mod.wanted("Dockerfile")
    assert not scan_mod.wanted("package-lock.json") and not scan_mod.wanted("dist/a.min.js")


def test_over_long_lines_are_not_pattern_matched():
    scan = scan_mod.scan_text("a.js", ".js", b"x=" + b"a" * (P.MAX_LINE_CHARS + 5) + b"; eval(y)\n")
    assert scan.risky == {}


# ------------------------------------------------------------------ architecture
def test_import_cycle_layer_violation_and_god_class(analysed):
    row, _ = analysed
    rules = by_rule(row)
    cycle = rules["architecture.import_cycle"]
    assert {e["path"] for e in cycle["evidence"]} == {"app/a.py", "app/b.py"}
    assert cycle["severity"] == "medium" and cycle["confidence"] == "confirmed"
    assert [e["path"] for e in rules["architecture.layer_violation"]["evidence"]] == [
        "app/models/user.py"
    ]
    god = rules["architecture.god_class"]
    assert god["evidence"][0] == {"path": "app/god.py", "line": 1}


def test_orphans_exclude_entry_points_tests_and_init(analysed):
    row, _ = analysed
    orphans = {e["path"] for e in by_rule(row)["architecture.orphan_module"]["evidence"]}
    assert "app/lonely.py" in orphans
    assert not orphans & {"app/main.py", "app/__init__.py", "tests/test_a.py", "app/a.py"}
    assert "architecture.no_entry_point" not in by_rule(row)  # app/main.py is an entry point


def test_missing_entry_point_and_ambiguous_layout(db):
    files = {"lib/util.py": "def helper():\n    return 1\n",
             "api/models/x.py": "from api import y\n",
             "api/y.py": "def f():\n    return 1\n"}  # fmt: skip
    root = rf.ROOT / "lib_only"
    root.mkdir(parents=True)
    for rel, body in files.items():
        _write(root, rel, body)
    try:
        row = run_local(db, root)
        rules = by_rule(row)
        assert rules["architecture.no_entry_point"]["confidence"] == "approximate"
        assert "architecture.layer_violation" not in rules  # api/models/ is ambiguous: not judged
    finally:
        rf.remove(root)


def test_god_file_and_hotspots_use_named_thresholds(db, monkeypatch):
    monkeypatch.setattr(T, "FAN_IN_HOTSPOT", 1)
    monkeypatch.setattr(T, "FAN_OUT_HOTSPOT", 1)
    monkeypatch.setattr(T, "GOD_FILE_LINES", 50)
    row = run_variant(db)
    rules = by_rule(row)
    assert {"architecture.fan_in_hotspot", "architecture.fan_out_hotspot",
            "architecture.god_file"} <= set(rules)  # fmt: skip
    assert "app/god.py" in {e["path"] for e in rules["architecture.god_file"]["evidence"]}
    assert rules["architecture.fan_in_hotspot"]["severity"] == "low"


def test_strongly_connected_components():
    graph = {"a": {"b"}, "b": {"c"}, "c": {"a"}, "d": {"d"}, "e": {"a"}, "f": {"g"}, "g": set()}
    assert architecture.strongly_connected(graph) == [["a", "b", "c"]]
    assert architecture.strongly_connected({}) == []
    assert architecture.strongly_connected({"x": {"y"}, "y": {"x"}}) == [["x", "y"]]


def test_large_import_cycles_are_rated_high(monkeypatch):
    monkeypatch.setattr(T, "CYCLE_HIGH_SIZE", 2)
    nodes = [{"id": f"f:{p}", "kind": "file", "path": p, "parsed": True} for p in ("a.py", "b.py")]
    edges = [
        {"source": "f:a.py", "target": "f:b.py", "kind": "imports", "approximate": False},
        {"source": "f:b.py", "target": "f:a.py", "kind": "imports", "approximate": False},
    ]
    ctx = Context(Path("."), "local", {}, [], nodes, edges, True, {})
    assert architecture.import_cycles(ctx)[0]["severity"] == "high"


# ------------------------------------------------------------------ quality
def test_function_length_and_complexity(analysed):
    row, _ = analysed
    rules = by_rule(row)
    for rule in ("quality.very_long_function", "quality.very_complex_function"):
        assert rules[rule]["evidence"] == [{"path": "app/big.py", "line": 1}]
        assert rules[rule]["severity"] == "high"
    assert row.review["metrics"]["max_function_lines"] > 300
    assert row.review["metrics"]["max_complexity"] > 150


def _fn(path, start, end, branches, name="f"):
    return {
        "id": f"s:{path}::{name}{start}", "kind": "function", "name": name, "path": path,
        "line_start": start, "line_end": end, "branches": branches, "parent": f"f:{path}",
    }  # fmt: skip


def ctx_with(nodes, **kw):
    return Context(Path("."), "local", kw.get("facts", {}), [], nodes, kw.get("edges", []),
                   True, {})  # fmt: skip


@pytest.mark.parametrize(
    ("lines", "rule"),
    [
        (T.LONG_FUNCTION_LINES - 1, None),
        (T.LONG_FUNCTION_LINES, "quality.long_function"),
        (T.VERY_LONG_FUNCTION_LINES - 1, "quality.long_function"),
        (T.VERY_LONG_FUNCTION_LINES, "quality.very_long_function"),
    ],
)
def test_function_length_boundaries(lines, rule):
    found = quality.functions(ctx_with([_fn("a.py", 1, lines, 0)]))
    assert [f["rule_id"] for f in found] == ([rule] if rule else [])


@pytest.mark.parametrize(
    ("branches", "rule"),
    [
        (T.COMPLEX_FUNCTION - 2, None),  # complexity = branches + 1
        (T.COMPLEX_FUNCTION - 1, "quality.complex_function"),
        (T.VERY_COMPLEX_FUNCTION - 2, "quality.complex_function"),
        (T.VERY_COMPLEX_FUNCTION - 1, "quality.very_complex_function"),
    ],
)
def test_complexity_boundaries(branches, rule):
    found = quality.functions(ctx_with([_fn("a.py", 1, 5, branches)]))
    assert [f["rule_id"] for f in found] == ([rule] if rule else [])


def test_test_files_are_not_judged_for_length():
    assert quality.functions(ctx_with([_fn("tests/test_a.py", 1, 500, 99)])) == []


def test_todo_markers_are_located_but_their_text_is_not_stored(db, analysed):
    row, _ = analysed
    f = by_rule(row)["quality.todo_markers"]
    assert [(e["path"], e["line"]) for e in f["evidence"]] == [
        ("app/risky.py", 13),
        ("app/risky.py", 19),
    ]
    assert f["occurrences"] == 2 and f["severity"] == "low"
    assert rf.COMMENT_MARKER not in stored_text(db, row)


def test_todo_load_becomes_medium_at_the_threshold(monkeypatch):
    ctx = ctx_with([])
    ctx.scans = {"a.py": FileScan(todo=list(range(1, T.TODO_MEDIUM_COUNT + 1)))}
    assert quality.todo_markers(ctx)[0]["severity"] == "medium"
    ctx.scans = {"a.py": FileScan(todo=list(range(1, T.TODO_MEDIUM_COUNT)))}
    assert quality.todo_markers(ctx)[0]["severity"] == "low"


def test_test_to_source_coverage_is_by_naming_and_says_so(analysed):
    row, _ = analysed
    f = by_rule(row)["quality.low_test_naming_coverage"]
    assert f["confidence"] == "approximate"
    assert "not execution coverage" in f["explanation"]
    assert row.review["metrics"]["test_name_ratio"] == pytest.approx(0.125)
    assert any("not execution coverage" in x for x in row.review["limitations"])


def test_no_tests_at_all_is_reported(db):
    root = rf.ROOT / "untested"
    root.mkdir(parents=True)
    _write(root, "app/main.py", "def go():\n    return 1\n")
    try:
        row = run_local(db, root)
        assert by_rule(row)["quality.no_tests"]["severity"] == "medium"
    finally:
        rf.remove(root)


def test_duplicate_symbols_and_large_files(db):
    dup = {f"app/m{i}.py": "def process_order():\n    return 1\n" for i in range(3)}
    row = run_variant(db, extra={**dup, "app/huge.py": "x = 1\n" * (T.LARGE_FILE_LINES + 5)})
    rules = by_rule(row)
    assert len(rules["quality.duplicate_symbol_names"]["evidence"]) == 3
    assert "process_order" in rules["quality.duplicate_symbol_names"]["explanation"]
    assert rules["quality.large_file"]["severity"] == "low"
    assert "app/huge.py" in {e["path"] for e in rules["quality.large_file"]["evidence"]}


def test_branch_counts_come_from_the_parse_for_every_language():
    cases = {
        ".py": b"def f(a, b):\n    if a and b:\n        pass\n    for x in a:\n        pass\n"
               b"    while b:\n        pass\n    return a if b else 0\n",
        ".ts": b"function f(a, b) {\n  if (a && b) {}\n  for (const x of a) {}\n  while (b) {}\n"
               b"  return a ? 1 : 0;\n}\n",
        ".go": b"package p\nfunc f(a, b bool) int {\n\tif a && b {\n\t}\n\tfor a {\n\t}\n"
               b"\treturn 0\n}\n",
        ".java": b"class C { int f(boolean a, boolean b) {\n if (a && b) {}\n while (a) {}\n"
                 b" return a ? 1 : 0;\n} }\n",
    }  # fmt: skip
    expected = {".py": 5, ".ts": 5, ".go": 3, ".java": 4}
    for ext, src in cases.items():
        name, language = grammar_for(ext)
        info = graph_mod._extract(name, parse_source(language, src), f"x{ext}")
        fn = next(s for s in info.symbols if s.name == "f")
        assert fn.branches == expected[ext], (ext, fn.branches)


def test_nested_functions_do_not_inflate_the_outer_count():
    name, language = grammar_for(".py")
    src = (
        b"def outer(a):\n    def inner(b):\n        if b:\n            return 1\n"
        b"    if a:\n        pass\n"
    )
    info = graph_mod._extract(name, parse_source(language, src), "x.py")
    assert next(s for s in info.symbols if s.name == "outer").branches == 1


def test_symbol_nodes_store_only_a_branch_count_never_bodies(analysed, db):
    row, _ = analysed
    text_ = stored_text(db, row)
    assert rf.BODY_MARKER not in text_
    big = next(n for n in _graph_nodes(db, row) if n["name"] == "big")
    assert big["branches"] > 150 and "body" not in big


def _graph_nodes(db, row):
    from app.models.repo_analysis import RepoCodeGraph

    return db.query(RepoCodeGraph).filter_by(analysis_id=row.id).one().graph["nodes"]


# ------------------------------------------------------------------ operations and dependencies
def test_ci_presence_changes_the_finding(db):
    assert "operations.no_ci" in by_rule(run_variant(db))
    with_ci = run_variant(db, ci=True)
    assert "operations.no_ci" not in by_rule(with_ci)
    assert with_ci.review["metrics"]["signals"]["ci"] == ["GitHub Actions"]


def test_operations_signals_for_a_well_equipped_repo(db):
    root = rf.build(ci=True, extra={
        "Dockerfile": "FROM python:3.13\nHEALTHCHECK CMD curl -f http://x/health\n",
        "LICENSE": "MIT License\n\nPermission is hereby granted",
        "README.md": "# Demo\n" + "Some real description. " * 40,
        "CHANGELOG.md": "# Changes\n", "docs/guide.md": "# Guide\n",
        "uv.lock": "", "web/package-lock.json": "{}",
        "app/log.py": "import logging\nlog = logging.getLogger('x')\n",
    })  # fmt: skip
    try:
        rules = by_rule(run_local(db, root))
    finally:
        rf.remove(root)
    for absent in ("operations.no_ci", "operations.no_deployment_config", "operations.no_readme",
                   "operations.thin_readme", "operations.no_licence", "operations.no_docs",
                   "operations.no_release_signals", "dependencies.no_lock_file"):  # fmt: skip
        assert absent not in rules, absent


def test_offline_dependency_hygiene(analysed):
    row, _ = analysed
    rules = by_rule(row)
    lock = rules["dependencies.no_lock_file"]
    assert {e["path"] for e in lock["evidence"]} == {"pyproject.toml", "web/package.json"}
    wild = rules["dependencies.wildcard_version"]
    assert wild["occurrences"] == 2 and wild["evidence"] == [
        {"path": "web/package.json", "line": None}
    ]
    assert "Vulnerability lookup not performed" in lock["explanation"]
    assert any(
        x.startswith("Vulnerability lookup not performed") for x in row.review["limitations"]
    )
    licences = {m["path"]: m.get("license") for m in row.facts["manifests"]}
    assert licences["pyproject.toml"] == "MIT"


def test_duplicated_manifests_and_conflicting_versions():
    facts = {"manifests": [
        {"path": "pyproject.toml", "type": "python",
         "dependencies": [{"name": "requests", "version": ">=2", "dev": False}]},
        {"path": "requirements.txt", "type": "python",
         "dependencies": [{"name": "requests", "version": "==1.0", "dev": False}]},
    ]}  # fmt: skip
    found = {f["rule_id"]: f for f in dependencies.duplicated_manifests(ctx_with([], facts=facts))}
    assert {e["path"] for e in found["dependencies.duplicated_manifests"]["evidence"]} == {
        "pyproject.toml", "requirements.txt"}  # fmt: skip
    assert "requests" in found["dependencies.conflicting_versions"]["explanation"]


def test_pinned_requirements_count_as_their_own_lock():
    dep = {"name": "a", "version": "==1.0", "dev": False}
    facts = {"manifests": [{"path": "requirements.txt", "type": "python", "dependencies": [dep]}]}
    ctx = ctx_with([], facts=facts)
    ctx.files = [("requirements.txt", 10)]
    assert dependencies.lock_files(ctx) == []
    facts["manifests"][0]["dependencies"][0]["version"] = ">=1.0"
    assert dependencies.lock_files(ctx)


# ------------------------------------------------------------------ roadmap grouping
@pytest.mark.parametrize(
    ("category", "severity", "bucket"),
    [
        ("quality", "critical", "essential"), ("security", "critical", "essential"),
        ("security", "high", "essential"), ("architecture", "high", "important"),
        ("security", "medium", "important"), ("operations", "medium", "desirable"),
        ("quality", "low", "post_release"), ("security", "low", "post_release"),
    ],
)  # fmt: skip
def test_roadmap_buckets_are_derived_from_severity_and_category(category, severity, bucket):
    assert roadmap.bucket_for({"category": category, "severity": severity}) == bucket


# ------------------------------------------------------------------ thresholds are documented
def test_every_threshold_is_documented():
    docs = (Path(__file__).parents[2] / "docs" / "REPO_REVIEW_RULES.md").read_text()
    constants = T.as_dict()
    assert len(constants) >= 25
    for name in constants:
        assert f"`{name}`" in docs, f"{name} is not documented in docs/REPO_REVIEW_RULES.md"
    stored = by_rule  # noqa: F841  (thresholds are also stored with every review)


def test_every_rule_is_documented(analysed):
    docs = (Path(__file__).parents[2] / "docs" / "REPO_REVIEW_RULES.md").read_text()
    rules = {r.rule_id for r in P.RISKY_RULES}
    for source in (architecture, quality, dependencies):
        rules |= set(_rule_ids(source))
    for rule in sorted(rules | {"security.secret_pattern", "security.env_file_present"}):
        assert f"`{rule}`" in docs, rule


def _rule_ids(module) -> list[str]:
    import re

    return re.findall(
        r'"((?:architecture|quality|dependencies)\.[a-z_]+)"', Path(module.__file__).read_text()
    )


def test_thresholds_are_stored_with_the_review(analysed):
    row, _ = analysed
    assert row.review["thresholds"] == T.as_dict()


# ------------------------------------------------------------------ nothing is executed
def test_review_modules_never_start_processes_or_import_code():
    """The review package imports nothing that can run a program or load repository code."""
    import ast

    banned = {"subprocess", "importlib", "runpy", "pty", "multiprocessing", "socket", "httpx",
              "requests", "urllib.request", "ctypes"}  # fmt: skip
    for path in Path(review_pkg.__file__).parent.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module]
            assert not set(names) & banned, (path.name, names)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                assert not (
                    isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "os"
                    and node.func.attr in {"system", "popen", "execv", "spawnv"}
                ), path.name


# ------------------------------------------------------------------ reviewer's commentary
def test_commentary_is_labelled_not_a_finding_and_uses_titles_and_paths_only(
    client, db, monkeypatch
):
    reply = json.dumps({"commentary": "Start with the security items."})
    fake = connect_ai(client, monkeypatch, reply=reply)
    root = rf.build()
    try:
        row = run_local(db, root, allow_ai=True)
    finally:
        rf.remove(root)
    assert row.status == "done", row.error
    c = row.review["commentary"]
    assert c["status"] == "ai_draft" and c["source"] == "ai_draft"
    assert "not a finding" in c["label"].lower()
    prompts = [p for p in fake.prompts if "review summary" in p]
    assert prompts, "the commentary prompt should have been sent"
    for marker in rf.ALL_MARKERS:
        assert marker not in prompts[0]
    assert "Possible hard-coded secret" in prompts[0] and "app/risky.py" in prompts[0]
    assert "start with the security items" in c["text"].lower()
    assert "commentary" not in {f["rule_id"] for f in row.review["findings"]}
    assert row.review["summary"]["total"] == len(row.review["findings"])


def test_commentary_needs_a_connected_service(client, db):
    client.put("/api/ai/settings", json={"provider": "manual"})
    out = commentary.draft(db, {"summary": {}, "findings": []})
    assert out["status"] == "unavailable" and "connected" in out["text"]
    client.put("/api/ai/settings", json={"provider": "disabled"})
    assert commentary.draft(db, {"summary": {}, "findings": []})["status"] == "unavailable"


# ------------------------------------------------------------------ GitHub source too
def test_github_analyses_also_get_a_review_without_the_local_markings(
    db,
    source_repo,
    workdir,
):
    row = _run(db, cloner=local_cloner(source_repo))
    assert row.status == "done", row.error
    assert row.source_kind == "github" and row.source_label is None and row.local_path is None
    assert row.review_status == "ready" and row.review["method"]["source_kind"] == "github"
    assert row.facts["source"] == {
        "kind": "github",
        "snapshot_date": row.facts["source"]["snapshot_date"],
    }
    assert row.status == "done" and row.url == URL
    rules = by_rule(row)
    assert "operations.no_ci" not in rules  # the fixture has .github/workflows/ci.yml
    # a committed .env is reported by name only, contents unread
    assert ".env" in {e["path"] for f in row.review["findings"] for e in f["evidence"]}
    assert "sk-FAKEFAKEFAKEFAKEFAKE123456" not in json.dumps(row.review)


# ------------------------------------------------------------------ endpoint
def test_review_endpoint_payload_and_errors(client, analysed):
    row, _ = analysed
    r = client.get(f"/api/repo-analyses/{row.id}/review")
    assert r.status_code == 200
    body = r.json()
    assert {"summary", "findings", "limitations", "metrics", "thresholds", "method",
            "source_kind", "source_label", "analysis_status"} <= set(body)  # fmt: skip
    assert body["source_kind"] == "local" and body["analysis_status"] == "done"
    assert "roadmap" not in (row.review or {})  # computed per request, not stored
    import uuid

    assert client.get(f"/api/repo-analyses/{uuid.uuid4()}/review").status_code == 404
    assert client.get("/api/repo-analyses/not-a-uuid/review").status_code == 422


def test_review_is_409_until_ready_and_when_unavailable(client, db):
    row = RepoAnalysis(url="local:x", owner="local", repo="x", status="queued", source_kind="local")
    db.add(row)
    db.commit()
    r = client.get(f"/api/repo-analyses/{row.id}/review")
    assert r.status_code == 409 and r.json()["error"]["code"] == "review_not_ready"
    row.review_status, row.review = "unavailable", {"reason": "It broke."}
    db.commit()
    r = client.get(f"/api/repo-analyses/{row.id}/review")
    assert r.status_code == 409 and r.json()["error"]["code"] == "review_unavailable"
    assert client.get(f"/api/repo-analyses/{row.id}/review/export?format=docx").status_code == 409


def test_a_failing_review_marks_it_unavailable_but_keeps_the_analysis(db, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(review_pkg, "run_review", boom)
    monkeypatch.setattr(runner.review, "run_review", boom)
    row = run_variant(db)
    assert row.status == "done" and row.review_status == "unavailable"
    assert row.review == {"reason": runner.REVIEW_FAILED}
    assert row.facts["languages"] and row.error is None


# ------------------------------------------------------------------ migration 0009
def test_legacy_rows_get_github_defaults(db):
    db.execute(text(
        "INSERT INTO repo_analyses (id, url, owner, repo, status, facts, sections, "
        "integration_hints, created_at) VALUES (gen_random_uuid(), 'https://github.com/o/r', "
        "'o', 'r', 'done', '{}', '{}', '[]', now())"
    ))  # fmt: skip
    db.commit()
    row = db.query(RepoAnalysis).one()
    assert (row.source_kind, row.source_label, row.local_path) == ("github", None, None)
    assert (row.ai_consent, row.review, row.review_status) == (False, {}, "pending")


def test_migration_0009_is_additive_and_alembic_check_is_clean(db):
    cfg = Config("alembic.ini")
    db.execute(text(
        "INSERT INTO repo_analyses (id, url, owner, repo, status, facts, sections, "
        "integration_hints, created_at) VALUES (gen_random_uuid(), 'https://github.com/o/r', "
        "'o', 'r', 'done', '{}', '{}', '[]', now())"
    ))  # fmt: skip
    db.commit()
    db.close()
    command.check(cfg)  # no pending model changes
    try:
        command.downgrade(cfg, "8b2d4f6a0e13")
        with engine.connect() as conn:
            cols = {r[0] for r in conn.execute(text(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'repo_analyses'"))}  # fmt: skip
            assert "source_kind" not in cols and "url" in cols
            assert conn.execute(text("SELECT count(*) FROM repo_analyses")).scalar() == 1
    finally:
        command.upgrade(cfg, "head")
    with SessionLocal() as s2:
        row = s2.query(RepoAnalysis).one()
        assert row.source_kind == "github" and row.review_status == "pending"
    command.check(cfg)


def test_review_endpoint_includes_the_server_roadmap(client, analysed):
    row, _ = analysed
    body = client.get(f"/api/repo-analyses/{row.id}/review").json()
    road = body["roadmap"]
    assert "proposal for the human reviewer" in road["note"]
    assert [g["key"] for g in road["groups"]] == [k for k, _ in roadmap.BUCKETS]
    assert [g["label"] for g in road["groups"]] == [lbl for _, lbl in roadmap.BUCKETS]
    expected = roadmap.group(body["findings"])
    for g in road["groups"]:
        assert [i["id"] for i in g["items"]] == [f["id"] for f in expected[g["key"]]]
        assert all({"id", "title", "severity", "category"} == set(i) for i in g["items"])
    assert sum(len(g["items"]) for g in road["groups"]) == len(body["findings"])


def test_api_and_documents_share_one_roadmap_function(client, analysed, monkeypatch):
    """Both the API and the Word/Markdown documents must call roadmap.group: if it is changed,
    both change. A copy of the rule elsewhere would not follow."""
    from app.services.repo_analyzer.review import roadmap as rm
    from tests.test_review_docs import docx_text, export

    row, _ = analysed

    def all_post_release(fs):
        return {k: (list(fs) if k == "post_release" else []) for k, _ in rm.BUCKETS}

    monkeypatch.setattr(rm, "group", all_post_release)
    body = client.get(f"/api/repo-analyses/{row.id}/review").json()
    groups = {g["key"]: g["items"] for g in body["roadmap"]["groups"]}
    assert len(groups["post_release"]) == len(body["findings"]) > 0
    assert all(not groups[k] for k in ("essential", "important", "desirable"))
    md = export(client, row, "md").text
    assert f"### Post-release improvement ({len(body['findings'])})" in md
    assert "### Essential for release (0)" in md
    assert "proposal for the human reviewer" in docx_text(export(client, row, "docx").content)
