"""Repository code map (ADR 0014): tree-sitter graph, quests, quiz, explanations, progress.
No test touches the network; repositories are built in tmp_path."""

import json
from pathlib import Path

import httpx
import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.models.repo_analysis import RepoAnalysis, RepoCodeGraph, RepoExplorerProgress
from app.services import repo_analyzer as svc
from app.services.ai import provider as provider_mod
from app.services.repo_analyzer import code_graph as cg
from app.services.repo_analyzer import codemap, draft
from app.services.repo_analyzer.code_graph import graph as graph_mod
from app.services.repo_analyzer.code_graph import progress as progress_mod
from app.services.repo_analyzer.code_graph.parse import parse_source
from tests.test_repo_analyzer import _git, _run, _write, local_cloner

BODY_MARKER = "UNIQUE_BODY_MARKER_12345"
SECOND_LINE = "SECOND_DOC_LINE_MARKER"
FAKE_SECRET = "sk-FAKEFAKEFAKEFAKEFAKE123456"
OUTSIDE_FN = "outside_secret_function"
LEAK_FN = "leak_from_credentials_file"
URL = "https://github.com/octo/demo"

PY_FILES = {
    "app/__init__.py": "",
    "app/db.py": (
        "from sqlalchemy import create_engine\n\n\n"
        'class Base:\n    """Declarative base for every model."""\n\n\n'
        "def connect():\n    return create_engine('sqlite://')\n"
    ),
    "app/models.py": (
        "from app.db import Base\n\n\n"
        "class Item(Base):\n"
        f'    """An item row.\n\n    {SECOND_LINE}\n    """\n\n'
        "    def label(self, prefix: str) -> str:\n"
        f'        marker = "{BODY_MARKER}"\n'
        "        return prefix + marker\n\n\n"
        "class Leaky:\n"
        f'    """Holds token {FAKE_SECRET} for tests."""\n'
    ),
    "app/services.py": (
        "import os\nfrom app.models import Item\nfrom . import util\n\n\n"
        "def list_items():\n"
        '    """List every item."""\n'
        "    util.shout()\n"
        "    return Item().label()\n"
    ),
    "app/util.py": "def shout():\n    return 1\n",
    "app/main.py": (
        "from fastapi import FastAPI\nfrom app.services import list_items\n\n"
        "app = FastAPI()\n\n\n"
        '@app.get("/items")\n'
        "def read_items(limit: int):\n"
        '    """Return items."""\n'
        "    return list_items()\n"
    ),
    "tests/test_services.py": (
        "from app.services import list_items\n\n\ndef test_list():\n    assert list_items()\n"
    ),
    "config/credentials.py": f"def {LEAK_FN}():\n    pass\n",
    "big/huge.py": "# filler\n" * 80_000,
}


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def workdir(tmp_path, monkeypatch) -> Path:
    wd = tmp_path / "work"
    monkeypatch.setattr(get_settings(), "repo_analyzer_workdir", str(wd))
    return wd


def write_files(root: Path, files: dict[str, str]) -> None:
    for rel, text in files.items():
        _write(root, rel, text)


@pytest.fixture
def py_repo(tmp_path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    write_files(root, PY_FILES)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "out.py").write_text(f"def {OUTSIDE_FN}():\n    pass\n")
    (root / "app" / "linked.py").symlink_to(outside / "out.py")
    (root / "linkdir").symlink_to(outside, target_is_directory=True)
    _write(root, ".env", f"KEY={FAKE_SECRET}\n")
    return root


def build(root: Path, db, **limits):
    return cg.build_bundle(root, db, max_files=20000, max_bytes=10**9, limits=cg.Limits(**limits))


def node(result, kind: str, qname: str, path: str | None = None) -> dict:
    return next(
        n
        for n in result.nodes
        if n["kind"] == kind and n["qname"] == qname and (path is None or n["path"] == path)
    )


def edge_pairs(result, kind: str) -> set[tuple[str, str]]:
    return {(e["source"], e["target"]) for e in result.edges if e["kind"] == kind}


# ------------------------------------------------------------------ Python extraction
def test_python_symbols_edges_and_details(py_repo, db):
    result, _q, _z = build(py_repo, db)
    item = node(result, "class", "Item")
    assert item["bases"] == ["Base"] and item["doc"] == "An item row."
    assert item["line_start"] == 4 and item["line_end"] > item["line_start"]
    label = node(result, "method", "Item.label")
    assert label["signature"] == "(self, prefix: str)" and label["parent"] == item["id"]
    route = node(result, "function", "read_items")
    assert route["route"] == "GET /items" and route["decorators"] == ['app.get("/items")']
    assert route["signature"] == "(limit: int)" and route["doc"] == "Return items."
    assert "GET /items" in route["explanation"] and "web API" not in route["explanation"]
    ids = {n["id"] for n in result.nodes}
    imports = edge_pairs(result, "imports")
    assert ("f:app/main.py", "f:app/services.py") in imports  # absolute import resolved
    assert ("f:app/services.py", "f:app/models.py") in imports
    assert ("f:app/services.py", "f:app/util.py") in imports  # relative 'from . import util'
    assert (
        "f:app/main.py",
        "x:fastapi",
    ) in imports and "x:fastapi" in ids  # unresolved -> external
    assert not any(n["name"] == "os" for n in result.nodes)  # standard library is left out
    assert (item["id"], "s:app/db.py::Base") in edge_pairs(result, "inherits")
    calls = {(e["source"], e["target"]): e for e in result.edges if e["kind"] == "calls"}
    call = calls[(route["id"], "s:app/services.py::list_items")]
    assert call["approximate"] is True
    assert ("f:tests/test_services.py", "f:app/services.py") in edge_pairs(result, "tests_for")
    assert result.stats["languages"] == {"Python": 7}
    assert "fastapi" in result.stats["by_kind"] or result.stats["by_kind"]["external"] >= 1


def test_deterministic_explanations_have_neighbours_and_roles(py_repo, db):
    result, _q, _z = build(py_repo, db)
    services = node(result, "file", "app/services.py")
    assert "app/models.py" in services["uses"] and "app/main.py" in services["used_by"]
    assert "Used by:" in services["explanation"] and "Defines 1 function" in services["explanation"]
    test_file = node(result, "file", "tests/test_services.py")
    assert test_file["role"] == "tests"
    ext = node(result, "external", "sqlalchemy")
    assert ext["data_layer"] is True and "database" in ext["explanation"]
    assert all(n["explanation"] for n in result.nodes)


def test_nothing_sensitive_or_bodies_are_stored(py_repo, db):
    result, quests, quiz = build(py_repo, db)
    stored = json.dumps([result.nodes, result.edges, result.stats, result.truncated, quests, quiz])
    assert BODY_MARKER not in stored  # function body text
    assert SECOND_LINE not in stored  # only the first docstring line
    assert FAKE_SECRET not in stored  # redacted by privacy rules
    assert OUTSIDE_FN not in stored  # symlinked file never read
    assert LEAK_FN not in stored  # secret-looking file never read
    leaky = node(result, "class", "Leaky")
    assert "[redacted]" in leaky["doc"]
    paths = {n["path"] for n in result.nodes if n["path"]}
    assert "app/linked.py" not in paths and "config/credentials.py" not in paths
    assert result.stats["secret_like_files_skipped"] >= 2 and result.stats["symlinks_skipped"] >= 2
    for n in result.nodes:
        assert len(n.get("signature", "")) <= 200 and len(n.get("doc") or "") <= 200


def test_oversized_file_degrades_to_file_level(py_repo, db):
    result, _q, _z = build(py_repo, db)
    huge = node(result, "file", "big/huge.py")
    assert huge["parsed"] is False
    assert result.stats["files_too_large_or_unreadable"] == 1


def test_parse_time_budget_returns_none():
    from app.services.repo_analyzer.code_graph.languages import grammar_for

    _name, lang = grammar_for(".py")
    source = b"def f(x):\n    return x\n" * 50_000
    assert parse_source(lang, source, budget_seconds=0.0) is None
    assert parse_source(lang, b"x = 1\n", budget_seconds=5.0) is not None


def test_missing_grammar_degrades_to_file_level(py_repo, db, monkeypatch):
    monkeypatch.setattr(graph_mod, "grammar_for", lambda ext: None)
    result, quests, quiz = build(py_repo, db)
    assert result.stats["files_parsed"] == 0 and result.stats["grammars_unavailable"] == ["Python"]
    assert not any(n["kind"] in {"class", "function", "method"} for n in result.nodes)
    assert any(n["kind"] == "file" for n in result.nodes)
    assert edge_pairs(result, "imports") == set() and edge_pairs(result, "tests_for")
    assert all(s["node_id"].startswith("f:") for q in quests for s in q["steps"])


# ------------------------------------------------------------------ other languages
def test_javascript_and_typescript(tmp_path, db):
    write_files(
        tmp_path,
        {
            "web/src/lib/api.ts": (
                "/** Fetches the things. */\n"
                "export function fetchThings(page: number): Promise<void> {\n"
                f'  const x = "{BODY_MARKER}"; return helper(x);\n}}\n'
                "export const helper = (x: string) => x;\n"
            ),
            "web/src/components/Panel.tsx": (
                "import React from 'react';\n"
                "import { fetchThings } from '../lib/api';\n"
                "import '@/lib/api';\n"
                "// A panel.\n"
                "export class Panel extends React.Component {\n"
                "  render(a: number) { return fetchThings(a); }\n}\n"
            ),
            "server.js": (
                "const express = require('express');\n"
                "const api = require('./web/src/lib/api');\n"
                "class A extends Base { run(req, res) { return express(); } }\n"
            ),
        },
    )
    result, _q, _z = build(tmp_path, db)
    fetch = node(result, "function", "fetchThings")
    assert fetch["doc"] == "Fetches the things." and fetch["signature"] == "(page: number)"
    assert node(result, "function", "helper")["signature"] == "(x: string)"
    panel = node(result, "class", "Panel")
    assert panel["bases"] == ["React.Component"] and panel["doc"] == "A panel."
    assert node(result, "method", "Panel.render")
    imports = edge_pairs(result, "imports")
    assert ("f:web/src/components/Panel.tsx", "f:web/src/lib/api.ts") in imports
    assert ("f:web/src/components/Panel.tsx", "x:react") in imports
    assert ("f:server.js", "x:express") in imports  # require()
    assert ("f:server.js", "f:web/src/lib/api.ts") in imports
    assert BODY_MARKER not in json.dumps(result.nodes)
    assert result.stats["languages"] == {"JavaScript": 1, "TypeScript": 2}


def test_go(tmp_path, db):
    write_files(
        tmp_path,
        {
            "main.go": (
                'package main\n\nimport (\n\t"fmt"\n\t"example.com/demo/svc/util"\n'
                '\t"github.com/gin-gonic/gin/render"\n)\n\n'
                "// Server handles requests.\n// More text.\n"
                "type Server struct {\n\tBase\n\tname string\n}\n\n"
                "// Run starts the server.\n"
                f'func (s *Server) Run(a int) error {{\n\t_ = "{BODY_MARKER}"\n'
                "\tutil.Helper()\n\tfmt.Println()\n\treturn nil\n}\n\n"
                "type Base struct{}\n"
            ),
            "svc/util/util.go": "package util\n\n// Helper helps.\nfunc Helper() {}\n",
        },
    )
    result, _q, _z = build(tmp_path, db)
    server = node(result, "class", "Server")
    assert server["bases"] == ["Base"] and server["doc"] == "Server handles requests."
    run = node(result, "method", "Server.Run")
    assert run["signature"] == "(a int)" and run["doc"] == "Run starts the server."
    imports = edge_pairs(result, "imports")
    assert ("f:main.go", "d:svc/util") in imports  # package import resolved to a folder
    assert ("f:main.go", "x:github.com/gin-gonic/gin") in imports
    assert not any(n["name"] == "fmt" for n in result.nodes)
    assert (run["id"], node(result, "function", "Helper")["id"]) in edge_pairs(result, "calls")
    assert (server["id"], node(result, "class", "Base")["id"]) in edge_pairs(result, "inherits")
    assert BODY_MARKER not in json.dumps(result.nodes)


def test_java(tmp_path, db):
    base = "src/main/java/com/demo"
    write_files(
        tmp_path,
        {
            f"{base}/Service.java": (
                "package com.demo;\n\nimport com.demo.util.Helper;\n"
                "import org.springframework.web.bind.annotation.GetMapping;\n"
                "import javax.persistence.Entity;\nimport java.util.List;\n\n"
                "/**\n * A service.\n * More text.\n */\n"
                "public class Service extends Base implements Runnable {\n"
                '    @GetMapping("/hi")\n'
                "    public String hi(int a, String b) {\n"
                f'        String s = "{BODY_MARKER}";\n'
                "        Helper.assist();\n        return s;\n    }\n}\n"
            ),
            f"{base}/util/Helper.java": (
                "package com.demo.util;\npublic class Helper {\n"
                "    public static void assist() {}\n}\n"
            ),
            f"{base}/Base.java": "package com.demo;\npublic class Base {}\n",
            f"{base}/ServiceTest.java": "package com.demo;\npublic class ServiceTest {}\n",
        },
    )
    result, _q, _z = build(tmp_path, db)
    service = node(result, "class", "Service")
    assert service["doc"] == "A service." and "Base" in service["bases"]
    hi = node(result, "method", "Service.hi")
    assert hi["route"] == "GET /hi" and hi["signature"] == "(int a, String b)"
    imports = edge_pairs(result, "imports")
    sf = f"f:{base}/Service.java"
    assert (sf, f"f:{base}/util/Helper.java") in imports
    assert (sf, "x:org.springframework.web") in imports
    assert node(result, "external", "javax.persistence")["data_layer"] is True
    assert not any(n["name"].startswith("java.") for n in result.nodes)
    assert (service["id"], f"s:{base}/Base.java::Base") in edge_pairs(result, "inherits")
    assert (sf.replace("Service", "ServiceTest"), sf) in edge_pairs(result, "tests_for")
    assert BODY_MARKER not in json.dumps(result.nodes)


# ------------------------------------------------------------------ bounds
def test_bounds_keep_most_connected_and_record_truncation(py_repo, db):
    result, _q, _z = build(py_repo, db, max_files=4, max_symbols=3, max_edges=2)
    symbols = [n for n in result.nodes if n["kind"] in {"class", "function", "method"}]
    assert result.truncated["files"] is True
    assert result.truncated["symbols"] is True and len(symbols) <= 3
    assert result.truncated["edges"] is True and len(result.edges) <= 2
    ids = {n["id"] for n in result.nodes}
    assert all(e["source"] in ids and e["target"] in ids for e in result.edges)
    assert all(n["parent"] is None or n["parent"] in ids for n in result.nodes)
    assert result.truncated["limits"]["symbols"] == 3
    assert (
        len([n for n in result.nodes if n["kind"] == "file"]) == 4
    )  # shallowest files are kept first


def test_unbounded_repo_is_not_flagged_truncated(py_repo, db):
    result, _q, _z = build(py_repo, db)
    assert not any(result.truncated[k] for k in ("files", "symbols", "edges", "time"))


# ------------------------------------------------------------------ quests
def test_quests_reference_existing_nodes_and_follow_the_graph(py_repo, db):
    result, quests, _z = build(py_repo, db)
    ids = {n["id"] for n in result.nodes}
    assert {q["id"] for q in quests} == {
        "entry-point", "request-to-data", "core-classes", "how-tested",
    }  # fmt: skip
    for q in quests:
        assert q["steps"] and all(s["node_id"] in ids and s["instruction"] for s in q["steps"])
    request = next(q for q in quests if q["id"] == "request-to-data")
    assert request["steps"][0]["node_id"] == "s:app/main.py::read_items"
    assert request["steps"][-1]["node_id"] == "f:app/db.py"  # imports sqlalchemy
    entry = next(q for q in quests if q["id"] == "entry-point")
    assert entry["steps"][0]["node_id"] == "f:app/main.py"


def test_unsupported_quests_are_omitted(tmp_path, db):
    write_files(
        tmp_path, {"lib/a.py": "def one():\n    return 1\n\n\ndef two():\n    return one()\n"}
    )
    _result, quests, _z = build(tmp_path, db)
    assert quests == []  # no entry point, route, class, test or database import


def test_request_quest_needs_a_data_layer(py_repo, db):
    (py_repo / "app" / "db.py").write_text("class Base:\n    pass\n")
    _result, quests, _z = build(py_repo, db)
    assert "request-to-data" not in {q["id"] for q in quests}


# ------------------------------------------------------------------ quiz
def test_quiz_is_deterministic_and_drawn_from_the_graph(py_repo, db):
    result, _q, quiz = build(py_repo, db)
    again = build(py_repo, db)[2]
    assert quiz == again and 1 <= len(quiz) <= 20
    ids = {n["id"] for n in result.nodes}
    for q in quiz:
        assert len(q["choices"]) == 4 and len(set(q["choices"])) == 4
        assert 0 <= q["answer"] < 4 and q["explanation"] and q["id"].startswith("q")
        assert all(i in ids for i in q["node_ids"])
    graph_text = (
        {n["path"] for n in result.nodes if n["path"]}
        | {n["qname"] for n in result.nodes}
        | {b for n in result.nodes for b in n.get("bases", [])}
    )
    for q in quiz:  # every real distractor is something that exists in the graph
        for choice in q["choices"]:
            if q["kind"] != "extends":
                assert choice in graph_text
    imports_q = next(q for q in quiz if q["kind"] == "imports")
    label = imports_q["prompt"].removeprefix("Which file imports ").removesuffix("?")
    target = next(n for n in result.nodes if label in {n["path"], n["name"]})
    importers = {
        e["source"] for e in result.edges if e["kind"] == "imports" and e["target"] == target["id"]
    }
    importer_paths = {n["path"] for n in result.nodes if n["id"] in importers}
    assert imports_q["choices"][imports_q["answer"]] in importer_paths
    assert sum(1 for c in imports_q["choices"] if c in importer_paths) == 1


# ------------------------------------------------------------------ pipeline and API
@pytest.fixture
def source_repo(tmp_path) -> Path:
    root = tmp_path / "src"
    root.mkdir()
    _git(root, "init", "-q")
    _write(root, "README.md", "# Demo\n")
    write_files(root, {k: v for k, v in PY_FILES.items() if k != "big/huge.py"})
    _write(root, ".env", f"KEY={FAKE_SECRET}\n")
    _git(root, "add", "-A", "-f")
    _git(root, "commit", "-q", "-m", "init")
    return root


@pytest.fixture
def inline(monkeypatch, source_repo, workdir):
    monkeypatch.setattr(
        svc, "start_in_background", lambda aid: svc.run_analysis(aid, local_cloner(source_repo))
    )


@pytest.fixture
def analysis(client, inline) -> dict:
    r = client.post("/api/repo-analyses", json={"url": URL})
    assert r.status_code == 202, r.text
    return client.get(f"/api/repo-analyses/{r.json()['id']}").json()


def test_pipeline_stores_graph_and_exposes_it(client, analysis):
    assert analysis["status"] == "done"
    g = client.get(f"/api/repo-analyses/{analysis['id']}/graph")
    assert g.status_code == 200, g.text
    body = g.json()
    assert body["status"] == "ready" and body["nodes"] and body["edges"] and body["quests"]
    assert {"nodes", "edges", "stats", "truncated", "quests", "quiz", "ai"} <= set(body)
    assert body["quiz"] and all(
        set(q) == {"id", "kind", "prompt", "choices", "node_ids"} for q in body["quiz"]
    )  # no answers or explanations leak
    assert BODY_MARKER not in g.text and FAKE_SECRET not in g.text and SECOND_LINE not in g.text
    assert "answer" not in json.dumps(body["quiz"])


def test_mapping_status_is_visible_during_the_run(source_repo, workdir, db, monkeypatch):
    seen = []
    real = codemap.build_and_store

    def spy(db_, analysis_id, *a, **kw):
        seen.append(db_.get(RepoAnalysis, analysis_id).status)
        return real(db_, analysis_id, *a, **kw)

    monkeypatch.setattr(codemap, "build_and_store", spy)
    row = _run(db, cloner=local_cloner(source_repo))
    assert seen == ["mapping"] and row.status == "done"


def test_graph_failure_does_not_fail_the_analysis(source_repo, workdir, db, client, monkeypatch):
    def boom(*_a, **_kw):
        raise RuntimeError("/Users/someone/private exploded")

    monkeypatch.setattr(cg, "build_bundle", boom)
    row = _run(db, cloner=local_cloner(source_repo))
    assert row.status == "done" and row.facts["manifests"] is not None and row.sections
    g = client.get(f"/api/repo-analyses/{row.id}/graph").json()
    assert g["status"] == "unavailable" and g["nodes"] == []
    assert "/Users" not in json.dumps(g) and g["reason"]
    assert client.get(f"/api/repo-analyses/{row.id}/progress").status_code == 409


def test_graph_endpoint_errors(client, analysis):
    missing = "00000000-0000-0000-0000-000000000000"
    for path in ("graph", "progress"):
        r = client.get(f"/api/repo-analyses/{missing}/{path}")
        assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert client.get("/api/repo-analyses/not-a-uuid/graph").status_code == 422
    # an analysis created before the code map existed has no graph row
    with_db = client.post("/api/repo-analyses", json={"url": "https://github.com/octo/two"})
    assert with_db.status_code == 202
    with SessionLocal() as s:
        s.query(RepoCodeGraph).filter_by(analysis_id=analysis["id"]).delete()
        s.commit()
    r = client.get(f"/api/repo-analyses/{analysis['id']}/graph")
    assert r.status_code == 404 and r.json()["error"]["message"] == "Code map not found."


def _graph(client, analysis):
    return client.get(f"/api/repo-analyses/{analysis['id']}/graph").json()


def test_progress_xp_is_computed_server_side(client, analysis):
    base = f"/api/repo-analyses/{analysis['id']}/progress"
    start = client.get(base).json()
    assert start["xp"] == 0 and start["level"] == 1 and start["visited"] == []
    g = _graph(client, analysis)
    by_id = {n["id"]: n for n in g["nodes"]}
    entry = next(q for q in g["quests"] if q["id"] == "entry-point")
    visited = [entry["steps"][0]["node_id"], "s:app/main.py::read_items"]
    r = client.put(
        base, json={"visited": visited, "xp": 99999, "level": 50, "quiz_results": {"q1": 1}}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    # file 5 + function 10, plus 20 for the entry-quest step and 20 for the request-quest step
    expected = 5 + 10 + 20 + 20
    assert body["xp"] == expected and body["level"] == 2 and body["quiz_results"] == {}
    assert body["quest_steps"]["entry-point"] == [0]
    assert client.get(base).json()["xp"] == expected  # persisted
    # opening every node of a quest completes it and earns the bonus
    all_ids = sorted(by_id)
    full = client.put(base, json={"visited": all_ids}).json()
    assert full["xp"] > expected and full["level"] > 1 and full["quests_completed"]
    assert full["xp"] == progress_mod.compute(by_id, g["quests"], set(all_ids), {})["xp"]
    assert client.put(base, json={"visited": []}).json()["xp"] == 0  # can be reset by the client


def test_progress_rejects_unknown_nodes_and_bad_bodies(client, analysis):
    base = f"/api/repo-analyses/{analysis['id']}/progress"
    r = client.put(base, json={"visited": ["f:not/in/the/graph.py"]})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert client.put(base, json={"visited": "x"}).status_code == 422
    assert client.get(base).json()["visited"] == []  # nothing was stored


def test_quiz_answers_score_once_on_the_server(client, analysis):
    base = f"/api/repo-analyses/{analysis['id']}"
    quiz = _graph(client, analysis)["quiz"]
    q = quiz[0]
    with SessionLocal() as s:
        stored = s.query(RepoCodeGraph).filter_by(analysis_id=analysis["id"]).one().quiz
    answer = next(x for x in stored if x["id"] == q["id"])["answer"]
    wrong = (answer + 1) % 4
    r = client.post(f"{base}/quiz/{q['id']}/answer", json={"choice": wrong})
    assert r.status_code == 200 and r.json()["correct"] is False and r.json()["explanation"]
    assert r.json()["already_answered"] is False
    assert client.get(f"{base}/progress").json()["xp"] == 0
    # retrying with the right answer shows it is right but earns nothing
    r = client.post(f"{base}/quiz/{q['id']}/answer", json={"choice": answer})
    assert r.json()["correct"] is True and r.json()["already_answered"] is True
    assert client.get(f"{base}/progress").json()["xp"] == 0
    # a first-time correct answer earns XP
    q2 = quiz[1]
    ans2 = next(x for x in stored if x["id"] == q2["id"])["answer"]
    assert client.post(f"{base}/quiz/{q2['id']}/answer", json={"choice": ans2}).json()["correct"]
    prog = client.get(f"{base}/progress").json()
    assert prog["xp"] == 25 and prog["quiz_results"][q2["id"]] == {"choice": ans2, "correct": True}
    # the client cannot overwrite quiz results through PUT
    client.put(f"{base}/progress", json={"visited": [], "quiz_results": {}})
    assert client.get(f"{base}/progress").json()["xp"] == 25


def test_quiz_answer_errors(client, analysis):
    base = f"/api/repo-analyses/{analysis['id']}"
    assert client.post(f"{base}/quiz/q999/answer", json={"choice": 0}).status_code == 404
    qid = _graph(client, analysis)["quiz"][0]["id"]
    assert client.post(f"{base}/quiz/{qid}/answer", json={"choice": 7}).status_code == 422
    assert client.post(f"{base}/quiz/{qid}/answer", json={"choice": -1}).status_code == 422
    assert client.post(f"{base}/quiz/{qid}/answer", json={}).status_code == 422


def test_migration_tables_and_cascade_delete(client, analysis, db):
    from sqlalchemy import inspect

    insp = inspect(db.get_bind())
    assert {c["name"] for c in insp.get_columns("repo_code_graphs")} >= {
        "analysis_id", "graph", "stats", "truncated", "quests", "quiz", "ai", "created_at",
    }  # fmt: skip
    assert {c["name"] for c in insp.get_columns("repo_explorer_progress")} >= {
        "analysis_id", "visited", "quest_steps", "quiz_results", "xp", "level", "updated_at",
    }  # fmt: skip
    client.put(f"/api/repo-analyses/{analysis['id']}/progress", json={"visited": ["f:app/main.py"]})
    assert db.query(RepoCodeGraph).count() == 1 and db.query(RepoExplorerProgress).count() == 1
    assert client.delete(f"/api/repo-analyses/{analysis['id']}").status_code == 204
    db.expire_all()
    assert db.query(RepoCodeGraph).count() == 0 and db.query(RepoExplorerProgress).count() == 0


# ------------------------------------------------------------------ AI explanations
class Responder:
    """Fake AI service: explains each requested item id, or returns canned text."""

    def __init__(self, items_reply=None):
        self.items_reply = items_reply
        self.prompts: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        prompt = json.dumps(body["messages"])
        self.prompts.append(body["messages"][1]["content"])
        user = body["messages"][1]["content"]
        if "items (JSON)" in user:
            if self.items_reply is not None:
                content = self.items_reply
            else:
                raw = user.split("items (JSON) ===\n", 1)[1].split("\n=== END UNTRUSTED", 1)[0]
                content = json.dumps({i["id"]: f"Explains {i['name']}." for i in json.loads(raw)})
        else:
            content = json.dumps({k: f"Drafted {k}." for k in draft.SECTION_KEYS})
        assert prompt
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


def connect(client, monkeypatch, responder: Responder) -> Responder:
    real = httpx.Client
    monkeypatch.setattr(
        provider_mod.httpx,
        "Client",
        lambda **kw: real(transport=httpx.MockTransport(responder.handler), **kw),
    )
    r = client.put(
        "/api/ai/settings",
        json={"provider": "openai_compatible", "preset": "ollama",
              "base_url": "http://localhost:11434/v1", "model": "m"},
    )  # fmt: skip
    assert r.status_code == 200, r.text
    return responder


def test_ai_off_keeps_deterministic_explanations(client, analysis):
    g = _graph(client, analysis)
    assert g["ai"]["status"] == "unavailable" and g["ai"]["prompt_pack"] is None
    assert g["ai"]["items"] and all(v["source"] == "unavailable" for v in g["ai"]["items"].values())
    assert all(n["explanation"] for n in g["nodes"])


def test_ai_connected_drafts_with_untrusted_markers_and_no_bodies(
    source_repo, workdir, db, client, monkeypatch
):
    fake = connect(client, monkeypatch, Responder())
    row = _run(db, cloner=local_cloner(source_repo))
    assert row.status == "done"
    g = client.get(f"/api/repo-analyses/{row.id}/graph").json()
    assert g["ai"]["status"] == "ai_draft"
    assert all(v["source"] == "ai_draft" for v in g["ai"]["items"].values())
    assert g["ai"]["items"]["f:app/main.py"]["text"] == "Explains app/main.py."
    prompts = [p for p in fake.prompts if "items (JSON)" in p]
    assert prompts
    for p in prompts:
        assert "BEGIN UNTRUSTED DATA" in p and "END UNTRUSTED DATA" in p
        assert "not stated in the repository" in p
        assert BODY_MARKER not in p and SECOND_LINE not in p and FAKE_SECRET not in p
        assert "read_items" in p or "app/" in p
    assert BODY_MARKER not in json.dumps(g)


def test_ai_batches_and_caps(db, client, monkeypatch):
    from app.services.repo_analyzer.code_graph import explain

    nodes = [
        {"id": f"s:{i}", "kind": "function", "qname": f"f{i}", "path": "a.py", "degree": i,
         "uses": [], "used_by": []}
        for i in range(200)
    ] + [
        {"id": f"f:{i}", "kind": "file", "qname": f"m{i}.py", "path": f"m{i}.py", "degree": i,
         "uses": [], "used_by": []}
        for i in range(100)
    ]  # fmt: skip
    chosen = explain.select_nodes(nodes)
    assert sum(1 for n in chosen if n["kind"] == "file") == 40
    assert sum(1 for n in chosen if n["kind"] == "function") == 80
    assert (
        max(n["degree"] for n in chosen) == 199
        and min(n["degree"] for n in chosen if n["kind"] == "file") == 60
    )


def test_ai_bad_answer_does_not_fail_the_analysis(source_repo, workdir, db, client, monkeypatch):
    connect(client, monkeypatch, Responder(items_reply="Sorry, I cannot help with that."))
    row = _run(db, cloner=local_cloner(source_repo))
    assert row.status == "done"
    g = client.get(f"/api/repo-analyses/{row.id}/graph").json()
    assert g["status"] == "ready" and g["ai"]["status"] == "unavailable"
    assert all(v["source"] == "unavailable" for v in g["ai"]["items"].values())
    assert all(n["explanation"] for n in g["nodes"])


def test_ai_answer_ignores_unknown_ids_and_redacts(source_repo, workdir, db, client, monkeypatch):
    reply = json.dumps({"f:app/main.py": f"Starts it. token = {FAKE_SECRET}", "f:made/up.py": "x"})
    connect(client, monkeypatch, Responder(items_reply=reply))
    row = _run(db, cloner=local_cloner(source_repo))
    items = client.get(f"/api/repo-analyses/{row.id}/graph").json()["ai"]["items"]
    assert "f:made/up.py" not in items
    assert FAKE_SECRET not in items["f:app/main.py"]["text"]
    assert items["f:app/main.py"]["source"] == "ai_draft"


def test_ai_copy_and_paste_mode_and_paste_back(source_repo, workdir, db, client):
    assert client.put("/api/ai/settings", json={"provider": "manual"}).status_code == 200
    row = _run(db, cloner=local_cloner(source_repo))
    assert row.status == "done"
    g = client.get(f"/api/repo-analyses/{row.id}/graph").json()
    pack = g["ai"]["prompt_pack"]
    assert g["ai"]["status"] == "prompt_only" and pack["node_ids"]
    assert all(v["source"] == "prompt_only" for v in g["ai"]["items"].values())
    assert "BEGIN UNTRUSTED DATA" in pack["prompt"] and BODY_MARKER not in pack["prompt"]
    answer = json.dumps({"f:app/main.py": "The starting point."})
    r = client.post(
        f"/api/repo-analyses/{row.id}/explanations/paste", json={"manual_response": answer}
    )
    assert r.status_code == 200, r.text
    assert r.json()["ai"]["items"]["f:app/main.py"] == {
        "text": "The starting point.", "source": "ai_draft",
    }  # fmt: skip
    assert r.json()["ai"]["prompt_pack"] is None
    again = client.post(
        f"/api/repo-analyses/{row.id}/explanations/paste", json={"manual_response": answer}
    )
    assert again.status_code == 409 and again.json()["error"]["code"] == "no_prompt_pending"


def test_ai_paste_back_rejects_malformed_answer(source_repo, workdir, db, client):
    client.put("/api/ai/settings", json={"provider": "manual"})
    row = _run(db, cloner=local_cloner(source_repo))
    r = client.post(
        f"/api/repo-analyses/{row.id}/explanations/paste", json={"manual_response": "just prose"}
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "ai_format"
    missing = "00000000-0000-0000-0000-000000000000"
    assert (
        client.post(
            f"/api/repo-analyses/{missing}/explanations/paste", json={"manual_response": "x"}
        ).status_code
        == 404
    )
