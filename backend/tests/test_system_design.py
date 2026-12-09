# ruff: noqa: E501  (prose strings and patterns are one per line)
"""System design analysis, slice 1 (ADR 0023). Synthetic repositories only; no database, no network."""

from pathlib import Path

import pytest

from app.services import system_design
from app.services.repo_analyzer import facts as facts_mod
from app.services.repo_analyzer.manifests import manifest_kind, parse_manifest
from app.services.system_design import availability
from app.services.system_design.rules import META, RULES, reference_markdown

REFERENCE = Path(__file__).resolve().parents[2] / "docs" / "SYSTEM_DESIGN_RULES.md"


def make(tmp_path: Path, files: dict[str, str], constraints: dict | None = None) -> dict:
    for rel, text in files.items():
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    walked = facts_mod.walk(tmp_path, 5000, 50 * 1024 * 1024)["files"]
    manifests, dockerfiles, compose = [], [], []
    for rel, _ in walked:
        if manifest_kind(Path(rel).name):
            manifests.append(parse_manifest(tmp_path / rel, rel)[0])
        if facts_mod.DOCKERFILE.search(rel):
            dockerfiles.append(rel)
        if facts_mod.COMPOSE.search(rel):
            compose.append(rel)
    facts = {
        "manifests": manifests,
        "containers": {"dockerfiles": dockerfiles, "compose_files": compose},
    }
    return system_design.analyse(tmp_path, facts, constraints)


def item(report: dict, item_id: str) -> dict:
    return next(i for i in report["checklist"] if i["id"] == item_id)


def rules(report: dict) -> set[str]:
    return {f["rule_id"] for f in report["findings"]}


API = (
    "from fastapi import FastAPI\napp = FastAPI()\n\n"
    "@app.get('/items')\ndef items():\n    return []\n"
)
BARE = "[project]\nname='x'\nversion='1'\ndependencies=['fastapi']\n"


def test_empty_repository_is_all_not_determinable(tmp_path):
    report = make(tmp_path, {"README.md": "# x\n"})
    assert report["findings"] == []
    assert report["verdict"]["verdict"] == "PASS"
    assert all(i["status"] == "not_determinable" for i in report["checklist"])
    assert "Static analysis only" in report["limitations"][0]


def test_service_without_authentication_asks_for_a_decision(tmp_path):
    report = make(tmp_path, {"pyproject.toml": BARE, "app/main.py": API})
    assert "design.no_authentication" in rules(report)
    assert item(report, "authentication")["status"] == "missing"
    assert report["verdict"]["verdict"] == "REVIEW_REQUIRED"  # provisional policy finding
    assert item(report, "health_checks")["status"] == "missing"
    assert item(report, "authorisation")["status"] == "not_determinable"


def test_authentication_present_but_no_permission_check(tmp_path):
    files = {
        "pyproject.toml": "[project]\nname='x'\nversion='1'\ndependencies=['fastapi','pyjwt']\n",
        "app/main.py": API,
    }
    report = make(tmp_path, files)
    assert item(report, "authentication")["status"] == "present"
    assert "design.no_authorisation" in rules(report)
    assert "design.no_authentication" not in rules(report)


def test_authorisation_present(tmp_path):
    files = {
        "pyproject.toml": "[project]\nname='x'\nversion='1'\ndependencies=['fastapi','pyjwt']\n",
        "app/main.py": API + "def admin(user):\n    require_role(user, 'admin')\n",
    }
    report = make(tmp_path, files)
    assert item(report, "authorisation")["status"] == "present"


def test_health_endpoint_and_probe(tmp_path):
    files = {
        "pyproject.toml": BARE,
        "app/main.py": API + "@app.get('/health')\ndef health():\n    return {}\n",
        "Dockerfile": "FROM python:3.13\nHEALTHCHECK CMD curl -f http://localhost/health\n",
    }
    report = make(tmp_path, files)
    assert item(report, "health_checks")["status"] == "present"
    assert "design.no_health_check" not in rules(report)


def test_single_database_container_is_a_single_point_of_failure(tmp_path):
    files = {
        "pyproject.toml": "[project]\nname='x'\nversion='1'\ndependencies=['fastapi','psycopg2']\n",
        "app/main.py": API,
        "docker-compose.yml": "services:\n  db:\n    image: postgres:17\n  api:\n    image: x\n",
    }
    report = make(tmp_path, files)
    assert {
        "design.single_database_instance",
        "design.no_backup_evidence",
        "design.no_migrations",
    } <= rules(report)
    assert "PostgreSQL" in item(report, "databases")["summary"]
    assert item(report, "single_server")["status"] == "partial"
    assert item(report, "single_server")["basis"] == "inferred"


def test_replication_and_migrations_and_backups_clear_the_findings(tmp_path):
    files = {
        "pyproject.toml": "[project]\nname='x'\nversion='1'\ndependencies=['fastapi','psycopg2','alembic']\n",
        "app/main.py": API,
        "alembic/env.py": "# alembic\n",
        "Makefile": "backup:\n\tpg_dump x\n",
        "docker-compose.yml": "services:\n  db:\n    image: postgres:17\n  db_replica:\n    image: postgres:17\n",
    }
    report = make(tmp_path, files)
    got = rules(report)
    assert (
        not {"design.single_database_instance", "design.no_backup_evidence", "design.no_migrations"}
        & got
    )


def test_replicas_and_balancer(tmp_path):
    base = {"pyproject.toml": BARE, "app/main.py": API}
    lonely = make(
        tmp_path / "a",
        {
            **base,
            "docker-compose.yml": "services:\n  api:\n    image: x\n    deploy:\n      replicas: 3\n",
        },
    )
    assert "design.replicas_without_balancer" in rules(lonely)
    assert item(lonely, "single_server")["status"] == "present"
    balanced = make(
        tmp_path / "b",
        {
            **base,
            "docker-compose.yml": "services:\n  api:\n    image: x\n    deploy:\n      replicas: 3\n  lb:\n    image: nginx\n",
        },
    )
    assert "design.replicas_without_balancer" not in rules(balanced)
    assert item(balanced, "load_balancing")["status"] == "present"


def test_load_balancing_is_not_determinable_without_deployment(tmp_path):
    report = make(tmp_path, {"pyproject.toml": BARE, "app/main.py": API})
    lb = item(report, "load_balancing")
    assert lb["status"] == "not_determinable" and lb["owner_to_state"]


def test_in_memory_state_blocks_scaling(tmp_path):
    report = make(tmp_path, {"pyproject.toml": BARE, "app/main.py": "sessions = {}\n" + API})
    assert "design.in_memory_state" in rules(report)
    assert item(report, "scaling")["status"] == "partial"


def test_cache_finding_needs_the_owners_request_rate(tmp_path):
    files = {"pyproject.toml": BARE, "app/main.py": API}
    assert "design.no_cache" not in rules(make(tmp_path / "a", files))
    assert item(make(tmp_path / "c", files), "caching")["status"] == "not_determinable"
    busy = make(tmp_path / "b", files, {"requests_per_second": 500})
    assert "design.no_cache" in rules(busy)
    quiet = make(tmp_path / "d", files, {"requests_per_second": 5})
    assert "design.no_cache" not in rules(quiet)


def test_api_versioning_and_pagination(tmp_path):
    routes = "".join(f"@app.get('/r{i}')\ndef r{i}():\n    return []\n" for i in range(5))
    report = make(
        tmp_path / "a",
        {
            "pyproject.toml": BARE,
            "app/main.py": "from fastapi import FastAPI\napp = FastAPI()\n" + routes,
        },
    )
    assert {"design.no_api_versioning", "design.unpaginated_list"} <= rules(report)
    versioned = routes.replace("'/r", "'/v1/r")
    paged = make(
        tmp_path / "b", {"pyproject.toml": BARE, "app/main.py": "limit = 10\n" + versioned}
    )
    assert not {"design.no_api_versioning", "design.unpaginated_list"} & rules(paged)


def test_unversioned_api_description_for_framework_without_docs(tmp_path):
    routes = "".join(f"app.get('/r{i}', (req, res) => res.json([]));\n" for i in range(3))
    pkg = '{"name":"x","dependencies":{"express":"4.0.0"}}'
    report = make(tmp_path / "a", {"package.json": pkg, "server.js": routes})
    assert "design.no_api_description" in rules(report)
    described = make(
        tmp_path / "b",
        {"package.json": pkg, "server.js": routes, "openapi.yaml": "openapi: 3.0.0\n"},
    )
    assert "design.no_api_description" not in rules(described)


def test_outbound_calls_timeout_and_retries(tmp_path):
    code = "import requests\n\ndef f():\n    requests.get('https://example.invalid/x')\n    requests.get('https://example.invalid/y', timeout=3)\n"
    report = make(tmp_path, {"pyproject.toml": BARE, "app/client.py": code})
    untimed = next(
        f for f in report["findings"] if f["rule_id"] == "design.outbound_call_no_timeout"
    )
    assert [e["line"] for e in untimed["evidence"]] == [4]
    assert "design.no_retry_or_breaker" in rules(report)
    assert item(report, "resilience")["status"] == "partial"


def test_security_and_observability_present(tmp_path):
    deps = "['fastapi','slowapi','pydantic','prometheus-client']"
    report = make(
        tmp_path,
        {
            "pyproject.toml": f"[project]\nname='x'\nversion='1'\ndependencies={deps}\n",
            "app/main.py": API,
        },
    )
    assert item(report, "security")["status"] == "present"
    assert item(report, "observability")["status"] == "present"
    assert not {
        "design.no_rate_limiting",
        "design.no_input_validation",
        "design.no_metrics_or_tracing",
    } & rules(report)


def test_protocols_detected(tmp_path):
    files = {
        "pyproject.toml": "[project]\nname='x'\nversion='1'\ndependencies=['fastapi','strawberry-graphql','websockets']\n",
        "app/main.py": API,
        "proto/x.proto": "syntax = 'proto3';\n",
    }
    summary = item(make(tmp_path, files), "api_protocols")["summary"]
    assert all(name in summary for name in ("REST", "GraphQL", "gRPC", "WebSocket"))


def test_findings_have_evidence_keys_and_no_text(tmp_path):
    secret = "UNIQUE_BODY_MARKER_99887"
    report = make(tmp_path, {"pyproject.toml": BARE, "app/main.py": API + f"# {secret}\n"})
    assert secret not in str(report)
    keys = [f["key"] for f in report["findings"]]
    assert len(keys) == len(set(keys))
    assert all(f["id"].startswith("D-") for f in report["findings"])
    assert report == report  # plain data
    assert all(
        f["effect"] in ("policy", "signal", "advice") and f["tier"] != "gating"
        for f in report["findings"]
    )


def test_only_policy_findings_drive_the_verdict(tmp_path):
    report = make(tmp_path, {"pyproject.toml": BARE, "app/main.py": API})
    drivers = {r["rule_id"] for r in report["verdict"]["reasons"]}
    assert drivers == {"design.no_authentication"}


def test_constraints_are_cleaned(tmp_path):
    cleaned = system_design.clean_constraints(
        {
            "users": 100,
            "requests_per_second": -4,
            "availability_target_percent": 100,
            "data_gb": True,
            "x": 1,
        }
    )
    assert cleaned == {"users": 100}


def test_availability_arithmetic():
    assert availability.series([99.9, 99.9]) == pytest.approx(99.8001)
    assert availability.parallel([99.9, 99.9]) == pytest.approx(99.9999)
    assert availability.describe(availability.downtime_seconds_per_year(99.9)) == "8.8 hours"
    assert availability.describe(availability.downtime_seconds_per_year(99.99)) == "52.6 minutes"


def test_availability_illustration_uses_only_owner_input(tmp_path):
    files = {
        "pyproject.toml": "[project]\nname='x'\nversion='1'\ndependencies=['fastapi','psycopg2']\n",
        "app/main.py": API,
        "docker-compose.yml": "services:\n  db:\n    image: postgres:17\n",
    }
    assert make(tmp_path / "a", files)["availability"] is None
    shown = make(tmp_path / "b", files, {"availability_target_percent": 99.9})["availability"]
    assert shown["single_points"] == ["application instance", "database instance"]
    assert shown["combined_percent_in_series"] == pytest.approx(99.8001, abs=1e-4)
    assert "not a measurement" in shown["note"]


def test_registry_and_reference_document(tmp_path):
    assert set(RULES) == set(META)
    assert all(rule.startswith("design.") for rule in RULES)
    assert REFERENCE.read_text(encoding="utf-8") == reference_markdown()


def test_generic_names_and_pattern_literals_do_not_count_as_evidence(tmp_path):
    code = (
        API
        + "def verify_token(value):\n    return value\n"
        + 'PATTERN = r"""(get_current_user|has_permission|SOCK_DGRAM)"""\n'
        + "import re\nX = re.compile(r'login_required')\n"
    )
    report = make(tmp_path, {"pyproject.toml": BARE, "app/main.py": code})
    assert item(report, "authentication")["status"] == "missing"
    assert item(report, "authorisation")["status"] == "not_determinable"
    assert "UDP" not in item(report, "api_protocols")["summary"]


def test_test_folders_are_not_evidence(tmp_path):
    files = {
        "pyproject.toml": BARE,
        "app/main.py": API,
        "tests/test_x.py": "def test_a(): login_required = 1\n",
    }
    assert item(make(tmp_path, files), "authentication")["status"] == "missing"


def test_database_finding_points_at_deployment_files(tmp_path):
    files = {
        "pyproject.toml": "[project]\nname='x'\nversion='1'\ndependencies=['fastapi','psycopg2']\n",
        "app/main.py": API,
        "docker-compose.yml": "services:\n  db:\n    image: postgres:17\n",
    }
    found = next(
        f
        for f in make(tmp_path, files)["findings"]
        if f["rule_id"] == "design.single_database_instance"
    )
    assert [e["path"] for e in found["evidence"]] == ["docker-compose.yml"]


DB_FILES = {
    "pyproject.toml": "[project]\nname='x'\nversion='1'\ndependencies=['fastapi','psycopg2','redis','celery','pyjwt']\n",
    "app/main.py": API + "import requests\nrequests.get('https://example.invalid', timeout=3)\n",
    "docker-compose.yml": "services:\n  db:\n    image: postgres:17\n  lb:\n    image: nginx\n",
}


def test_trade_offs_only_for_detected_choices(tmp_path):
    empty = make(tmp_path / "a", {"README.md": "# x\n"})
    assert empty["trade_offs"] == []
    full = make(tmp_path / "b", DB_FILES)
    ids = {n["id"] for n in full["trade_offs"]}
    assert {
        "api_style",
        "data_model",
        "cache_update",
        "async",
        "outbound",
        "session_token",
        "balancing",
    } <= ids
    assert "realtime" not in ids
    note = next(n for n in full["trade_offs"] if n["id"] == "session_token")
    assert "JWT" in note["reading"] and len(note["options"]) == 2 and note["basis"] == "inferred"


def test_diagram_nodes_and_edges_are_inferred_and_consistent(tmp_path):
    report = make(tmp_path, DB_FILES)
    graph = report["diagram"]
    ids = {n["id"] for n in graph["nodes"]}
    assert {"app", "clients", "external"} <= ids
    assert any(n["label"] == "PostgreSQL" for n in graph["nodes"])
    assert all(
        e["source"] in ids and e["target"] in ids and e["basis"] == "inferred"
        for e in graph["edges"]
    )
    assert any(e["kind"] == "async" for e in graph["edges"])  # the queue
    assert [e["target"] for e in graph["edges"] if e["source"] == "clients"] == ["balancer:nginx"]


def test_diagram_is_empty_with_a_reason_when_nothing_was_found(tmp_path):
    graph = make(tmp_path, {"README.md": "# x\n"})["diagram"]
    assert graph["nodes"] == [] and "nothing to draw" in graph["note"]


def test_calls_through_a_client_object_are_found(tmp_path):
    timed = (
        "import httpx\n\ndef f():\n    with httpx.Client(timeout=5) as client:\n"
        "        return client.post('https://example.invalid/x')\n"
    )
    report = make(tmp_path / "a", {"pyproject.toml": BARE, "app/c.py": timed})
    assert item(report, "resilience")["status"] != "not_determinable"
    assert "design.outbound_call_no_timeout" not in rules(report)
    untimed = timed.replace("timeout=5", "")
    bad = make(tmp_path / "b", {"pyproject.toml": BARE, "app/c.py": untimed})
    lines = [
        e["line"]
        for f in bad["findings"]
        if f["rule_id"] == "design.outbound_call_no_timeout"
        for e in f["evidence"]
    ]
    assert lines == [4, 5]


def test_client_like_names_without_a_client_are_ignored(tmp_path):
    code = "def f(client):\n    return client.get('x')\n"
    report = make(tmp_path, {"pyproject.toml": BARE, "app/c.py": code})
    assert item(report, "resilience")["status"] == "not_determinable"
