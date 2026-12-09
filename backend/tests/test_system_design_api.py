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
