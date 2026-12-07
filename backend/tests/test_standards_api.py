# ruff: noqa: E501  (test data and assertions are written one case per line)
"""Standards adoption API (ADR 0020, slice 1): POST /api/standards/recommend and /preview.
The guarantee under test: both calls only read; the project folder is byte-identical afterwards."""

import hashlib
import os
from pathlib import Path

import pytest

from app.db import SessionLocal
from app.services import repo_analyzer as svc
from app.services.standards_adoption import preview as pv
from tests import review_fixtures as rf

RECOMMEND = "/api/standards/recommend"
PREVIEW = "/api/standards/preview"


def tree_hash(root: Path) -> str:
    """Names, kinds, link targets, file bytes and modification times of everything below root
    (including .git), so any created, changed or removed entry changes the result."""
    h = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        for name in sorted(dirnames + filenames):
            p = Path(dirpath) / name
            st = p.lstat()
            h.update(f"{p.relative_to(root)}|{st.st_mode}|{st.st_mtime_ns}|".encode())
            if p.is_symlink():
                h.update(os.readlink(p).encode())
            elif p.is_file():
                h.update(p.read_bytes())
    return h.hexdigest()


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


def recommend(client, source, **extra):
    return client.post(
        RECOMMEND, json={"source": source, "agent_targets": ["claude_code", "generic"], **extra}
    )


def preview(client, source, **extra):
    return client.post(
        PREVIEW, json={"source": source, "agent_targets": ["claude_code", "generic"], **extra}
    )


# ------------------------------------------------------------------ recommend
def test_recommend_returns_review_stack_conventions_and_recommendations(client, connected):
    r = recommend(client, connected)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["source"]["kind"] == "project" and body["source"]["label"] == "Test project"
    assert body["review"]["summary"]["total"] > 0 and body["review"]["reused_analysis"] is False
    assert body["stack"]["language"] == "Python" and "FastAPI" in body["stack"]["frameworks"]
    labels = {c["id"] for c in body["existing_conventions"]}
    assert {"readme", "ci", "tests"} <= labels
    ids = {x["id"] for x in body["recommendations"]}
    assert {"std.remove_committed_secret_files", "std.rotate_exposed_secrets", "std.pin_dependencies",
            "std.split_large_files", "std.split_long_functions", "std.break_import_cycles"} <= ids  # fmt: skip
    assert "std.ci" not in ids  # the fixture has CI, so no gap
    for rec in body["recommendations"]:
        assert set(rec) >= {
            "id",
            "title",
            "reason",
            "finding_rule_ids",
            "effort",
            "risk",
            "plan_step",
            "default_selected",
        }
    assert body["folder"] == {
        "default_name": "engineering-standards",
        "available": True,
        "problem": None,
    }
    assert [p["file"] for p in body["pointer_files"]] == ["CLAUDE.md", "AGENTS.md"]
    assert "AGENT_INSTRUCTIONS.md" in body["handover"]


def test_recommend_marks_an_existing_pointer_file(client, connected, repo):
    (repo / "AGENTS.md").write_text("mine\n")
    body = recommend(client, connected).json()
    assert {p["file"]: p["exists"] for p in body["pointer_files"]} == {
        "CLAUDE.md": False,
        "AGENTS.md": True,
    }
    assert "agent_files" in {c["id"] for c in body["existing_conventions"]}


def test_recommend_reports_a_taken_default_folder_name(client, connected, repo):
    (repo / "engineering-standards").mkdir()
    body = recommend(client, connected).json()
    assert body["folder"]["available"] is False and "already exists" in body["folder"]["problem"]


def test_registered_folder_source(client, repo):
    root = client.post("/api/document-roots", json={"name": "Registered", "path": str(repo)}).json()
    body = recommend(client, {"kind": "folder", "id": root["id"]}).json()
    assert body["source"]["label"] == "Registered" and body["recommendations"]


def test_analysis_source_reuses_the_stored_review(client, repo):
    with SessionLocal() as db:
        row = svc.create_local_analysis(db, str(repo), False)
        svc.run_analysis(row.id)
        analysis_id = str(row.id)
    body = recommend(client, {"kind": "analysis", "id": analysis_id}).json()
    assert body["review"]["reused_analysis"] is True and body["recommendations"]


def test_unknown_or_unready_sources_are_refused(client, project):
    missing = "00000000-0000-0000-0000-00000000dead"
    for kind in ("project", "folder", "analysis"):
        assert recommend(client, {"kind": kind, "id": missing}).status_code == 404
    assert (
        recommend(client, {"kind": "project", "id": project["id"]}).status_code == 404
    )  # no folder connected


def test_a_github_analysis_is_not_a_folder_source(client):
    from app.models.repo_analysis import RepoAnalysis

    with SessionLocal() as db:
        row = RepoAnalysis(
            url="https://github.com/o/r",
            owner="o",
            repo="r",
            status="done",
            review_status="ready",
            review={},
            facts={},
        )
        db.add(row)
        db.commit()
        rid = str(row.id)
    r = recommend(client, {"kind": "analysis", "id": rid})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_a_folder_that_became_a_system_area_is_refused_like_registered_folders(
    client, project, repo
):
    from app.db import SessionLocal as S
    from app.models import ProjectConnection

    with (
        S() as db
    ):  # the stored path is re-validated at use; simulate a path changed since it was connected
        db.add(ProjectConnection(project_id=project["id"], path="/etc"))
        db.commit()
    r = recommend(client, {"kind": "project", "id": project["id"]})
    assert r.status_code == 422 and "cannot be used" in r.json()["error"]["message"]
    assert "/etc" not in r.text


def test_validation_of_the_request_body(client, connected):
    bad = [
        {"source": {"kind": "url", "id": connected["id"]}},
        {"source": {"kind": "project", "id": "not-a-uuid"}},
        {"source": connected, "agent_targets": []},
        {"source": connected, "agent_targets": ["claude_code", "claude_code"]},
        {"source": connected, "agent_targets": ["emacs"]},
        {"source": connected, "extra": 1, "agent_targets": "claude_code"},
        {},
    ]
    for payload in bad:
        assert client.post(RECOMMEND, json=payload).status_code == 422, payload


# ------------------------------------------------------------------ preview
def test_preview_returns_exact_files_hashes_and_a_token(client, connected, repo):
    rec = recommend(client, connected).json()
    selected = [r["id"] for r in rec["recommendations"] if r["default_selected"]]
    r = preview(client, connected, selected=selected, pointer_files=["CLAUDE.md"])
    assert r.status_code == 200, r.text
    p = r.json()
    paths = [f["path"] for f in p["files"]]
    assert paths[0] == "engineering-standards/README.md" and "CLAUDE.md" in paths
    assert len([x for x in paths if x.startswith("engineering-standards/")]) == 9
    for f in p["files"]:
        assert f["sha256"] == hashlib.sha256(f["text"].encode()).hexdigest()
    assert p["writes_nothing"] is True and p["total_bytes"] <= p["max_bytes"] == 200 * 1024
    assert [r["id"] for r in p["recommendations"]] == [
        i for i in [x["id"] for x in rec["recommendations"]] if i in selected
    ]
    token = p["confirmation"]
    assert token["token"] and token["content_hash"] == pv.content_hash(p["files"])
    assert pv.verify_token(
        token["token"],
        f"project:{connected['id']}",
        repo.resolve(),
        "engineering-standards",
        token["content_hash"],
    )
    assert not pv.verify_token(
        token["token"],
        f"project:{connected['id']}",
        repo.resolve(),
        "renamed",
        token["content_hash"],
    )


def test_preview_contains_no_secret_values_or_code_bodies(client, connected):
    p = preview(
        client,
        connected,
        selected=[r["id"] for r in recommend(client, connected).json()["recommendations"]],
        pointer_files=["AGENTS.md"],
    ).json()
    blob = "\n".join(f["text"] for f in p["files"])
    for marker in rf.ALL_MARKERS:
        assert marker not in blob


def test_a_custom_folder_name_flows_into_paths_and_instructions(client, connected):
    p = preview(client, connected, folder_name="team-standards", pointer_files=["CLAUDE.md"]).json()
    assert {f["path"].split("/")[0] for f in p["files"] if f["kind"] == "standards"} == {
        "team-standards"
    }
    assert (
        "team-standards/AGENT_INSTRUCTIONS.md"
        in next(f for f in p["files"] if f["path"] == "CLAUDE.md")["text"]
    )
    assert "team-standards/AGENT_INSTRUCTIONS.md" in p["handover"]


@pytest.mark.parametrize(
    "name", ["../x", "a/b", "..", ".git", "", "a b", "x" * 101, "node_modules", "app"]
)
def test_hostile_or_taken_folder_names_are_refused(client, connected, name):
    r = preview(client, connected, folder_name=name)
    assert r.status_code == 422, name
    assert (
        r.json()["error"]["details"][0]["field"] in ("folder_name",)
        or r.json()["error"]["code"] == "validation_error"
    )


def test_unknown_selection_and_unoffered_pointer_file_are_refused(client, connected):
    assert preview(client, connected, selected=["std.nonsense"]).status_code == 422
    assert preview(client, connected, selected=["../../etc"]).status_code == 422
    assert (
        preview(client, connected, selected=["std.ci"]).status_code == 422
    )  # CI exists in the fixture: not offered
    r = client.post(
        PREVIEW,
        json={"source": connected, "agent_targets": ["generic"], "pointer_files": ["CLAUDE.md"]},
    )
    assert r.status_code == 422
    assert preview(client, connected, pointer_files=["README.md"]).status_code == 422


def test_an_existing_pointer_file_is_left_alone_with_a_warning(client, connected, repo):
    (repo / "CLAUDE.md").write_text("mine\n")
    p = preview(client, connected, pointer_files=["CLAUDE.md"]).json()
    assert not [f for f in p["files"] if f["kind"] == "pointer"]
    assert any("CLAUDE.md already exists" in w for w in p["warnings"])


# ------------------------------------------------------------------ nothing is written
def test_both_calls_leave_the_project_folder_byte_identical(client, connected, repo):
    before = tree_hash(repo)
    listing = sorted(os.listdir(repo))
    for _ in range(2):
        assert recommend(client, connected).status_code == 200
        r = preview(
            client,
            connected,
            selected=["std.pin_dependencies"],
            pointer_files=["CLAUDE.md", "AGENTS.md"],
            folder_name="standards",
        )
        assert r.status_code == 200
        assert preview(client, connected, folder_name="../x").status_code == 422
    assert tree_hash(repo) == before and sorted(os.listdir(repo)) == listing
    assert (
        not (repo / "standards").exists()
        and not (repo / "CLAUDE.md").exists()
        and not (repo / "engineering-standards").exists()
    )


def test_the_tree_hash_helper_detects_a_change(repo):
    before = tree_hash(repo)
    (repo / "new.txt").write_text("x")
    assert tree_hash(repo) != before


def test_symlinks_are_never_followed_and_nothing_outside_is_read(
    client, project, repo, tmp_path_factory
):
    outside = repo.parent / f"outside_{repo.name}"
    outside.mkdir()
    (outside / "leak.py").write_text('SECRET_OUTSIDE = "OUTSIDE_LINK_MARKER_7781"\n')
    os.symlink(outside, repo / "linked_dir")
    os.symlink(outside / "leak.py", repo / "linked_file.py")
    os.symlink("/nonexistent-target", repo / "CLAUDE.md")  # a dangling link still counts as present
    try:
        assert (
            client.put(
                f"/api/projects/{project['id']}/connection", json={"path": str(repo)}
            ).status_code
            == 200
        )
        src = {"kind": "project", "id": project["id"]}
        before = tree_hash(repo)
        body = recommend(client, src).json()
        assert {p["file"]: p["exists"] for p in body["pointer_files"]}["CLAUDE.md"] is True
        p = preview(client, src, pointer_files=["AGENTS.md"]).json()
        assert "OUTSIDE_LINK_MARKER_7781" not in "\n".join(f["text"] for f in p["files"]) + str(
            body
        )
        assert "linked_dir" not in "\n".join(f["text"] for f in p["files"])
        assert tree_hash(repo) == before
    finally:
        rf.remove(outside)


def test_a_symlinked_folder_name_in_the_project_is_taken(client, connected, repo):
    os.symlink("/nonexistent-target", repo / "engineering-standards")
    assert preview(client, connected).status_code == 422


# ------------------------------------------------------------------ request guard
@pytest.mark.parametrize("path", [RECOMMEND, PREVIEW])
def test_guard_on_the_new_endpoints(client, connected, path):
    body = {"source": connected}
    assert client.post(path, json=body, headers={"host": "attacker.example"}).status_code == 403
    r = client.post(path, json=body, headers={"origin": "http://evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "origin_not_allowed"
    r = client.post(
        path, content="source=1", headers={"content-type": "application/x-www-form-urlencoded"}
    )
    assert r.status_code == 415
    r = client.post(path, content="{}", headers={"content-type": "text/plain"})
    assert r.status_code == 415
    assert (
        client.post(path, json=body, headers={"origin": "http://localhost:3010"}).status_code == 200
    )
    assert client.get(path).status_code == 405
