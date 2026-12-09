# ruff: noqa: E501
"""System design analysis API (ADR 0023, slice 2): POST /api/system-design/analyse only reads."""

import pytest

from tests import review_fixtures as rf
from tests.test_standards_api import tree_hash

URL = "/api/system-design/analyse"


@pytest.fixture
def repo():
    root = rf.build(ci=True)
    yield root
    rf.remove(root)


@pytest.fixture
def connected(client, project, repo):
    r = client.put(f"/api/projects/{project['id']}/connection", json={"path": str(repo)})
    assert r.status_code == 200, r.text
    return {"kind": "project", "id": project["id"]}


def test_analyse_returns_the_report_and_changes_nothing(client, connected, repo):
    before = tree_hash(repo)
    r = client.post(
        URL,
        json={
            "source": connected,
            "constraints": {"requests_per_second": 500, "availability_target_percent": 99.9},
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source"]["kind"] == "project" and str(repo) not in r.text
    assert {"checklist", "findings", "trade_offs", "diagram", "verdict", "limitations"} <= set(body)
    assert len(body["checklist"]) == 13
    assert body["constraints"] == {"requests_per_second": 500, "availability_target_percent": 99.9}
    assert tree_hash(repo) == before


def test_analyse_refuses_bad_input(client, connected):
    assert (
        client.post(
            URL, json={"source": connected, "constraints": {"availability_target_percent": 100}}
        ).status_code
        == 422
    )
    assert (
        client.post(URL, json={"source": connected, "constraints": {"users": -1}}).status_code
        == 422
    )
    assert (
        client.post(URL, json={"source": {"kind": "other", "id": connected["id"]}}).status_code
        == 422
    )
    missing = {"kind": "project", "id": "00000000-0000-0000-0000-000000000000"}
    assert client.post(URL, json={"source": missing}).status_code == 404


# ---------------------------------------------------------------- slice 3: saved analyses, waivers, comparison, exports
from app.db import SessionLocal  # noqa: E402
from app.models.system_design import DesignAnalysis, DesignFindingWaiver  # noqa: E402

WEB = "from fastapi import FastAPI\napp = FastAPI()\n\n@app.get('/items')\ndef items():\n    return []\n"


@pytest.fixture
def served(client, project):
    root = rf.build(extra={"app/web.py": WEB})
    r = client.put(f"/api/projects/{project['id']}/connection", json={"path": str(root)})
    assert r.status_code == 200, r.text
    yield {"root": root, "source": {"kind": "project", "id": project["id"]}}
    rf.remove(root)


def run(client, source, **constraints):
    r = client.post(URL, json={"source": source, "constraints": constraints})
    assert r.status_code == 200, r.text
    return r.json()


def finding(report, rule):
    return next(f for f in report["findings"] if f["rule_id"] == rule)


def test_analysis_is_saved_listed_and_fetched(client, served):
    body = run(client, served["source"])
    assert body["id"] and body["comparison"] is None
    listed = client.get("/api/system-design/analyses").json()["items"]
    assert [i["id"] for i in listed] == [body["id"]] and listed[0]["label"]
    again = client.get(f"/api/system-design/analyses/{body['id']}").json()
    assert again["id"] == body["id"] and len(again["checklist"]) == 13
    assert (
        client.get("/api/system-design/analyses/00000000-0000-0000-0000-000000000000").status_code
        == 404
    )


def test_the_folder_path_is_never_stored(client, served):
    run(client, served["source"])
    with SessionLocal() as db:
        text = str([r.report for r in db.query(DesignAnalysis)]) + str(
            [r.identity for r in db.query(DesignAnalysis)]
        )
    assert str(served["root"]) not in text


def test_waiver_changes_the_verdict_and_survives_the_next_run(client, served):
    first = run(client, served["source"])
    auth = finding(first, "design.no_authentication")
    assert first["verdict"]["verdict"] == "REVIEW_REQUIRED" and auth["waiver"] is None
    url = f"/api/system-design/analyses/{first['id']}/findings/{auth['key']}/waiver"
    assert client.put(url, json={"reason": "short"}).status_code == 422
    waived = client.put(url, json={"reason": "Local-only tool on one machine.", "owner": "Ada"})
    assert waived.status_code == 200, waived.text
    body = waived.json()
    assert body["verdict"]["verdict"] == "PASS" and body["verdict"]["waived"] == 1
    assert finding(body, "design.no_authentication")["waiver"]["owner"] == "Ada"
    item = next(i for i in body["checklist"] if i["id"] == "authentication")
    assert item["findings"][0]["waiver"]["reason"] == "Local-only tool on one machine."
    second = run(client, served["source"])
    assert finding(second, "design.no_authentication")["waiver"]["reason"].startswith("Local-only")
    assert second["verdict"]["verdict"] == "PASS"
    assert [f["rule_id"] for f in second["comparison"]["waived"]] == ["design.no_authentication"]
    assert client.delete(url).status_code == 200
    assert run(client, served["source"])["verdict"]["verdict"] == "REVIEW_REQUIRED"
    assert client.delete(url).status_code == 404


def test_waiver_on_an_unknown_finding_is_refused(client, served):
    first = run(client, served["source"])
    url = f"/api/system-design/analyses/{first['id']}/findings/nope/waiver"
    assert client.put(url, json={"reason": "A long enough reason."}).status_code == 404


def test_second_run_is_compared_with_the_first(client, served):
    first = run(client, served["source"])
    pyproject = served["root"] / "pyproject.toml"
    pyproject.write_text(
        pyproject.read_text().replace('"fastapi>=0.100"', '"fastapi>=0.100", "pyjwt"')
    )
    second = run(client, served["source"])
    cmp = second["comparison"]
    assert cmp["previous_id"] == first["id"]
    assert "design.no_authentication" in [f["rule_id"] for f in cmp["fixed"]]
    assert "design.no_authorisation" in [f["rule_id"] for f in cmp["new"]]
    assert cmp["still_open"]


def test_old_runs_beyond_the_limit_are_removed(client, served):
    from app.services.system_design import state

    first = run(client, served["source"])
    for _ in range(state.KEEP_PER_FOLDER + 2):
        run(client, served["source"])
    with SessionLocal() as db:
        assert db.query(DesignAnalysis).count() == state.KEEP_PER_FOLDER
        assert db.get(DesignAnalysis, first["id"]) is None


@pytest.mark.parametrize(
    "fmt, mime",
    [
        ("md", "text/markdown"),
        ("docx", "officedocument.wordprocessingml"),
        ("pdf", "application/pdf"),
        ("pptx", "officedocument.presentationml"),
    ],
)
def test_exports(client, served, fmt, mime):
    body = run(client, served["source"], availability_target_percent=99.9)
    r = client.get(f"/api/system-design/analyses/{body['id']}/export", params={"format": fmt})
    assert r.status_code == 200 and mime in r.headers["content-type"]
    assert (
        r.headers["x-content-type-options"] == "nosniff"
        and "attachment" in r.headers["content-disposition"]
    )
    assert str(served["root"]).encode() not in r.content


def test_markdown_export_content(client, served):
    body = run(client, served["source"], availability_target_percent=99.9)
    auth = finding(body, "design.no_authentication")
    client.put(
        f"/api/system-design/analyses/{body['id']}/findings/{auth['key']}/waiver",
        json={"reason": "Local-only tool on one machine."},
    )
    text = client.get(
        f"/api/system-design/analyses/{body['id']}/export", params={"format": "md"}
    ).text
    for part in (
        "## Result",
        "## Checklist",
        "## Accepted findings",
        "Local-only tool",
        "## Availability target",
        "## Credits",
        "No AI wrote it",
        "GPL-3.0",
    ):
        assert part in text
    assert (
        client.get(
            f"/api/system-design/analyses/{body['id']}/export", params={"format": "exe"}
        ).status_code
        == 422
    )


def test_waivers_table_holds_no_path(client, served):
    body = run(client, served["source"])
    auth = finding(body, "design.no_authentication")
    client.put(
        f"/api/system-design/analyses/{body['id']}/findings/{auth['key']}/waiver",
        json={"reason": "Local-only tool on one machine."},
    )
    with SessionLocal() as db:
        rows = db.query(DesignFindingWaiver).all()
        assert rows and all(
            r.identity.startswith("local:") and str(served["root"]) not in r.identity for r in rows
        )
