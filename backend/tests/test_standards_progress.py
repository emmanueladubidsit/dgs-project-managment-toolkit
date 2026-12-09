# ruff: noqa: E501  (test data and assertions are written one case per line)
"""Standards adoption re-review and plan progress (ADR 0020, slice 3): POST /api/standards/progress only reads."""

import json

import pytest

from app.services.standards_adoption import progress as pg
from app.services.standards_adoption import recommendations as R
from tests import review_fixtures as rf
from tests.test_standards_api import tree_hash
from tests.test_standards_apply import apply_req, issue

URL = "/api/standards/progress"


@pytest.fixture
def repo():
    root = rf.build(ci=True)
    yield root
    rf.remove(root)


@pytest.fixture
def adopted(client, project, repo):
    r = client.put(f"/api/projects/{project['id']}/connection", json={"path": str(repo)})
    assert r.status_code == 200, r.text
    source = {"kind": "project", "id": project["id"]}
    p = issue(
        client,
        source,
        selected=[
            x["id"]
            for x in client.post(
                "/api/standards/recommend",
                json={"source": source, "agent_targets": ["claude_code", "generic"]},
            ).json()["recommendations"]
        ],
        folder_name="engineering-standards",
        pointer_files=[],
    )
    assert (
        apply_req(
            client,
            source,
            p,
            selected=[x["id"] for x in p["recommendations"]],
            folder_name="engineering-standards",
            pointer_files=[],
        ).status_code
        == 201
    )
    return source


def progress(client, source, folder="engineering-standards"):
    return client.post(URL, json={"source": source, "folder_name": folder})


def test_progress_right_after_adoption_changes_nothing_and_only_the_kit_documents_are_fixed(
    client, adopted, repo
):
    before = tree_hash(repo)
    r = progress(client, adopted)
    assert r.status_code == 200, r.text
    body = r.json()
    assert tree_hash(repo) == before
    c = body["comparison"]
    assert (
        c["counts"]["new"] == 0
        and [x["rule_id"] for x in c["fixed"]] == ["operations.no_docs"]
        and c["counts"]["still_open"] > 0
    )
    assert body["kit"]["changed"] == [] and body["kit"]["missing"] == []
    assert str(repo) not in r.text
    first, last = body["steps"][0], body["steps"][-1]
    assert first["status"] == "not_readable" and last["status"] == "not_readable"
    assert any(s["status"] == "open" for s in body["steps"])


def test_fixing_things_shows_fixed_findings_and_resolved_steps(client, adopted, repo):
    (repo / "LICENSE").write_text(
        "MIT License\n\nPermission is hereby granted, free of charge, to any person obtaining a copy of this software.\n"
    )
    (repo / "README.md").write_text(
        "# Demo\n\n" + "A longer description of what this project does and how to run it.\n" * 20
    )
    body = progress(client, adopted).json()
    fixed_rules = {x["rule_id"] for x in body["comparison"]["fixed"]}
    assert "operations.no_licence" in fixed_rules
    by_id = {s["recommendation_id"]: s for s in body["steps"] if s["recommendation_id"]}
    assert by_id["std.add_licence"]["status"] == "resolved"
    assert "not proof" in by_id["std.add_licence"]["note"]


def test_a_new_problem_is_reported_as_new(client, adopted, repo):
    (repo / "app" / "extra.py").write_text("import os\n\n\ndef run(cmd):\n    os.system(cmd)\n")
    new = {x["rule_id"] for x in progress(client, adopted).json()["comparison"]["new"]}
    assert "security.shell_exec" in new


def test_edited_kit_files_are_information_not_failures(client, adopted, repo):
    (repo / "engineering-standards" / "README.md").write_text("edited\n")
    (repo / "engineering-standards" / "adoption-plan.md").unlink()
    body = progress(client, adopted).json()
    assert "engineering-standards/README.md" in body["kit"]["changed"]
    assert "engineering-standards/adoption-plan.md" in body["kit"]["missing"]
    assert body["steps"] == []


def test_refusals(client, adopted, repo, project):
    assert progress(client, adopted, "nothing-here").status_code == 404
    assert progress(client, adopted, "../escape").status_code == 422
    (repo / "engineering-standards" / "review-baseline.json").write_text("{not json")
    r = progress(client, adopted)
    assert r.status_code == 422 and r.json()["error"]["code"] == "baseline_invalid"
    missing = {"kind": "project", "id": "00000000-0000-0000-0000-000000000000"}
    assert progress(client, missing).status_code == 404


def test_step_titles_map_back_to_recommendation_ids(client, project, repo):
    r = client.put(f"/api/projects/{project['id']}/connection", json={"path": str(repo)})
    assert r.status_code == 200
    recs = client.post(
        "/api/standards/recommend",
        json={"source": {"kind": "project", "id": project["id"]}, "agent_targets": ["claude_code"]},
    ).json()["recommendations"]
    assert recs
    for rec in recs:
        assert pg.step_id(rec["title"]) == rec["id"], rec["title"]
    assert pg.step_id("Confirm the starting point") is None
    assert all(
        rid in {x for x in pg.STATIC_TITLES.values()} | {"std.lint_format"}
        for rid in (rec["id"] for rec in recs)
    )


def test_compare_is_by_rule_and_path():
    baseline = {
        "rows": [("a.rule", "x.py", "low"), ("b.rule", None, "low"), ("c.rule", "y.py", "low")],
        "truncated": True,
        "generated_at": "t",
    }
    findings = [
        {"rule_id": "a.rule", "evidence": [{"path": "X.py"}]},
        {"rule_id": "d.rule", "evidence": []},
    ]
    out = pg.compare(baseline, findings)
    inside = pg.compare(
        baseline, [*findings, {"rule_id": "z.rule", "evidence": [{"path": "kit/check.py"}]}], "kit"
    )
    assert inside["counts"] == out["counts"]
    assert out["counts"] == {"fixed": 2, "still_open": 1, "new": 1}
    assert out["baseline_truncated"] is True
    assert {"rule_id": "d.rule", "path": None} in out["new"]


def test_the_recommendation_table_has_not_drifted():
    assert set(pg.STATIC_TITLES.values()) <= set(R.PLAN_ORDER)
    assert json.dumps(pg.STATIC_TITLES)
