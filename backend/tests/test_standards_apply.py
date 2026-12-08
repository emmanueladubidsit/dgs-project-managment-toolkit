# ruff: noqa: E501  (test data and assertions are written one case per line)
"""Standards adoption apply and undo (ADR 0020, slice 2): the only write path into a project.
Projects live in pytest tmp_path folders; the guarantee under test is containment."""

import hashlib
import json
import os
import threading
from pathlib import Path

import pytest

from app.services.standards_adoption import apply as ap
from app.services.standards_adoption import preview as pv
from tests import review_fixtures as rf
from tests.test_standards_api import preview, tree_hash

APPLY = "/api/standards/apply"
UNDO = "/api/standards/undo"
TARGETS = ["claude_code", "generic"]


@pytest.fixture
def repo():
    """Under tests/_tmp_review like the slice 1 tests: pytest's own tmp dir is under /private/var,
    which the folder rules refuse as a system area. Links and victims still use tmp_path."""
    root = rf.build(ci=True)
    yield root
    rf.remove(root)


@pytest.fixture
def connected(client, project, repo):
    r = client.put(f"/api/projects/{project['id']}/connection", json={"path": str(repo)})
    assert r.status_code == 200, r.text
    return {"kind": "project", "id": project["id"]}


def body(source, p, **extra):
    """An apply request that approves exactly preview `p` (the options must repeat it)."""
    out = {
        "source": source, "agent_targets": TARGETS, "confirm": True,
        "confirmation_token": p["confirmation"]["token"],
    }  # fmt: skip
    out.update(extra)
    return out


def issue(client, source, **opts):
    r = preview(client, source, **opts)
    assert r.status_code == 200, r.text
    return r.json()


def apply_req(client, source, p, **opts):
    return client.post(APPLY, json=body(source, p, **opts))


def listing(root: Path) -> list[str]:
    return sorted(os.listdir(root))


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def content_snapshot(root: Path) -> dict:
    return {
        str(p.relative_to(root)): (p.read_bytes() if p.is_file() and not p.is_symlink() else None)
        for p in sorted(root.rglob("*"))
    }


def outside_hash(root: Path, skip: set[str]) -> str:
    """Tree hash of everything except the named top-level entries."""
    h = hashlib.sha256()
    for name in listing(root):
        if name in skip:
            continue
        p = root / name
        h.update(name.encode())
        h.update(tree_hash(p).encode() if p.is_dir() and not p.is_symlink() else p.read_bytes())
    return h.hexdigest()


# ---------------------------------------------------------------- success
def test_apply_writes_exactly_the_preview_files_and_a_matching_manifest(client, connected, repo):
    sel = ["std.pin_dependencies"]
    p = issue(client, connected, selected=sel, pointer_files=["CLAUDE.md"])
    others = outside_hash(repo, {"CLAUDE.md"})
    before = listing(repo)
    r = apply_req(client, connected, p, selected=sel, pointer_files=["CLAUDE.md"])
    assert r.status_code == 201, r.text
    out = r.json()
    folder = repo / "engineering-standards"
    assert listing(repo) == sorted(before + ["engineering-standards", "CLAUDE.md"])
    assert outside_hash(repo, {"CLAUDE.md", "engineering-standards"}) == others
    preview_paths = {f["path"] for f in p["files"]}
    assert {w["path"] for w in out["written"]} == preview_paths and out["skipped"] == []
    for f in p["files"]:
        if not f["path"].endswith("manifest.json"):
            assert (repo / f["path"]).read_text() == f["text"]
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["applied_at"] == out["applied_at"] and manifest["tool_version"]
    listed = {e["path"]: e for e in manifest["files"]}
    assert "engineering-standards/manifest.json" not in listed and "CLAUDE.md" in listed
    assert set(listed) | {"engineering-standards/manifest.json"} == preview_paths
    for path, e in listed.items():
        assert sha(repo / path) == e["sha256"] and (repo / path).stat().st_size == e["size"]
    assert (folder.stat().st_mode & 0o777) == 0o755
    assert all((f.stat().st_mode & 0o777) == 0o644 for f in folder.iterdir())
    assert not [n for n in listing(repo) if ".tmp-" in n]


def test_apply_does_not_change_git_state(client, connected, repo):
    git_before = tree_hash(repo / ".git")
    p = issue(client, connected)
    assert apply_req(client, connected, p).status_code == 201
    assert tree_hash(repo / ".git") == git_before


def test_custom_folder_name(client, connected, repo):
    p = issue(client, connected, folder_name="team-standards")
    r = apply_req(client, connected, p, folder_name="team-standards")
    assert r.status_code == 201 and (repo / "team-standards" / "manifest.json").is_file()


# ---------------------------------------------------------------- refusals
def test_confirm_must_be_true(client, connected, repo):
    p = issue(client, connected)
    before = tree_hash(repo)
    assert apply_req(client, connected, p, confirm=False).status_code == 422
    assert tree_hash(repo) == before


def test_existing_folder_or_file_of_that_name_is_a_409(client, connected, repo):
    p = issue(client, connected)
    (repo / "engineering-standards").mkdir()
    before = tree_hash(repo)
    r = apply_req(client, connected, p)
    assert r.status_code == 409 and r.json()["error"]["code"] == "folder_exists"
    (repo / "engineering-standards").rmdir()
    (repo / "engineering-standards").write_text("a file\n")
    assert apply_req(client, connected, p).status_code == 409
    (repo / "engineering-standards").unlink()
    (repo / "Engineering-Standards").write_text("case variant\n")
    assert apply_req(client, connected, p).status_code == 409
    assert (repo / "Engineering-Standards").read_text() == "case variant\n"
    assert before


def test_a_symlink_with_the_folder_name_is_refused_and_not_followed(
    client, connected, repo, tmp_path
):
    p = issue(client, connected)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    os.symlink(elsewhere, repo / "engineering-standards")
    r = apply_req(client, connected, p)
    assert r.status_code == 409 and os.listdir(elsewhere) == []
    (repo / "engineering-standards").unlink()
    os.symlink("/nonexistent-target", repo / "engineering-standards")
    assert apply_req(client, connected, p).status_code == 409
    assert os.readlink(repo / "engineering-standards") == "/nonexistent-target"


def test_a_symlinked_project_root_writes_only_to_its_real_target(client, project, repo, tmp_path):
    link = repo.parent / f"link-{repo.name}"
    os.symlink(repo, link)
    assert (
        client.put(
            f"/api/projects/{project['id']}/connection", json={"path": str(link)}
        ).status_code
        == 200
    )
    src = {"kind": "project", "id": project["id"]}
    p = issue(client, src)
    assert apply_req(client, src, p).status_code == 201
    link_still_a_link = link.is_symlink()
    link.unlink()
    assert (repo / "engineering-standards" / "manifest.json").is_file() and link_still_a_link


@pytest.mark.parametrize(
    "name",
    [
        "../x",
        "/tmp/x",
        "a/b",
        "..",
        ".",
        "a\\b",
        "x\x00y",
        "con",
        "src",
        " x",
        "x" * 80,
        ".env",
        "a..b",
    ],
)
def test_odd_folder_names_are_refused_and_write_nothing(client, connected, repo, name):
    p = issue(client, connected)
    before = tree_hash(repo)
    parent = listing(repo.parent)
    r = apply_req(client, connected, p, folder_name=name)
    assert r.status_code in (409, 422), r.text
    assert tree_hash(repo) == before and listing(repo.parent) == parent


def test_tampered_token_is_refused(client, connected, repo):
    p = issue(client, connected)
    before = tree_hash(repo)
    token = p["confirmation"]["token"]
    bad = token[:-3] + ("AAA" if not token.endswith("AAA") else "BBB")
    for t in (bad, "garbage-token", token.split(".")[0] + ".", "x" * 50):
        r = client.post(APPLY, json=body(connected, p, confirmation_token=t))
        assert r.status_code == 409 and r.json()["error"]["code"] == "confirmation_invalid"
    assert tree_hash(repo) == before


def test_token_for_another_folder_name_or_selection_is_refused(client, connected, repo):
    p = issue(client, connected, folder_name="one")
    before = tree_hash(repo)
    assert apply_req(client, connected, p, folder_name="two").status_code == 409  # other folder
    assert (
        apply_req(
            client, connected, p, folder_name="one", selected=["std.pin_dependencies"]
        ).status_code
        == 409
    )  # edited content
    assert (
        apply_req(client, connected, p, folder_name="one", pointer_files=["AGENTS.md"]).status_code
        == 409
    )
    assert tree_hash(repo) == before


def test_token_from_another_project_is_refused(client, connected, repo):
    p = issue(client, connected)
    other = rf.build(ci=True)
    proj2 = client.post("/api/projects", json={"name": "Second", "code": "SEC"})
    if proj2.status_code >= 300:
        pytest.skip("cannot create a second project in this fixture set")
    pid = proj2.json()["id"]
    assert (
        client.put(f"/api/projects/{pid}/connection", json={"path": str(other)}).status_code == 200
    )
    before = tree_hash(other)
    try:
        r = apply_req(client, {"kind": "project", "id": pid}, p)
        assert r.status_code == 409 and tree_hash(other) == before
    finally:
        rf.remove(other)


def test_expired_token_is_refused(client, connected, repo, monkeypatch):
    p = issue(client, connected)
    real = pv.time.time
    monkeypatch.setattr(pv.time, "time", lambda: real() + pv.TOKEN_SECONDS + 5)
    before = tree_hash(repo)
    r = apply_req(client, connected, p)
    assert r.status_code == 409 and tree_hash(repo) == before


def test_the_request_cannot_carry_file_text(client, connected, repo):
    p = issue(client, connected)
    evil = body(connected, p)
    evil["files"] = [{"path": "engineering-standards/README.md", "text": "pwned"}]
    r = client.post(APPLY, json=evil)
    assert r.status_code == 201  # unknown fields are ignored
    assert "pwned" not in (repo / "engineering-standards" / "README.md").read_text()


# ---------------------------------------------------------------- pointer files
def test_pointer_present_at_preview_is_never_touched(client, connected, repo):
    (repo / "CLAUDE.md").write_text("mine\n")
    p = issue(client, connected, pointer_files=["CLAUDE.md", "AGENTS.md"])
    r = apply_req(client, connected, p, pointer_files=["CLAUDE.md", "AGENTS.md"])
    assert r.status_code == 201, r.text
    assert (repo / "CLAUDE.md").read_text() == "mine\n" and (repo / "AGENTS.md").is_file()
    assert [s["path"] for s in r.json()["skipped"]] == ["CLAUDE.md"]


def test_pointer_that_appears_after_preview_is_skipped_and_reported(client, connected, repo):
    p = issue(client, connected, pointer_files=["CLAUDE.md", "AGENTS.md"])
    (repo / "AGENTS.md").write_text("late arrival\n")
    r = apply_req(client, connected, p, pointer_files=["CLAUDE.md", "AGENTS.md"])
    assert r.status_code == 201, r.text
    assert (repo / "AGENTS.md").read_text() == "late arrival\n"
    assert {s["path"] for s in r.json()["skipped"]} == {"AGENTS.md"}
    manifest = json.loads((repo / "engineering-standards" / "manifest.json").read_text())
    paths = {e["path"] for e in manifest["files"]}
    assert "CLAUDE.md" in paths and "AGENTS.md" not in paths
    assert (
        client.post(
            UNDO,
            json={"source": connected, "folder_name": "engineering-standards", "confirm": True},
        ).status_code
        == 200
    )
    assert (repo / "AGENTS.md").read_text() == "late arrival\n" and not (
        repo / "CLAUDE.md"
    ).exists()


def test_pointer_symlink_is_never_followed(client, connected, repo, tmp_path):
    p = issue(client, connected, pointer_files=["CLAUDE.md"])
    target = tmp_path / "victim.txt"
    target.write_text("victim\n")
    os.symlink(target, repo / "CLAUDE.md")
    r = apply_req(client, connected, p, pointer_files=["CLAUDE.md"])
    assert r.status_code == 201 and target.read_text() == "victim\n"
    assert os.path.islink(repo / "CLAUDE.md")


# ---------------------------------------------------------------- atomicity
@pytest.mark.parametrize("fail_on", [1, 4, 9, 10])
def test_failure_mid_write_leaves_nothing(client, connected, repo, monkeypatch, fail_on):
    p = issue(client, connected, pointer_files=["CLAUDE.md"])
    before = tree_hash(repo)
    real, calls = ap._write_file, {"n": 0}

    def flaky(directory, name, data):
        calls["n"] += 1
        if calls["n"] == fail_on:
            raise OSError("disk full")
        return real(directory, name, data)

    monkeypatch.setattr(ap, "_write_file", flaky)
    r = apply_req(client, connected, p, pointer_files=["CLAUDE.md"])
    assert r.status_code == 500
    assert calls["n"] == fail_on
    assert tree_hash(repo) == before and listing(repo) == sorted(os.listdir(repo))
    assert not [n for n in listing(repo) if "standards" in n or ".tmp-" in n or n == "CLAUDE.md"]


def test_failure_at_rename_leaves_nothing(client, connected, repo, monkeypatch):
    p = issue(client, connected, pointer_files=["AGENTS.md"])
    before = tree_hash(repo)

    def boom(*a, **k):
        raise OSError("rename failed")

    monkeypatch.setattr(ap.os, "rename", boom)
    r = apply_req(client, connected, p, pointer_files=["AGENTS.md"])
    assert r.status_code == 500
    assert tree_hash(repo) == before


# ---------------------------------------------------------------- idempotence and concurrency
def test_second_apply_with_the_same_token_fails(client, connected, repo):
    p = issue(client, connected)
    assert apply_req(client, connected, p).status_code == 201
    state = tree_hash(repo)
    r = apply_req(client, connected, p)
    assert r.status_code == 409 and r.json()["error"]["code"] == "folder_exists"
    assert tree_hash(repo) == state


def test_concurrent_applies_write_once(client, connected, repo):
    p = issue(client, connected)
    codes: list[int] = []

    def go():
        codes.append(apply_req(client, connected, p).status_code)

    threads = [threading.Thread(target=go) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(codes) == [201, 409, 409, 409, 409]
    assert not [n for n in listing(repo) if ".tmp-" in n]
    assert (repo / "engineering-standards" / "manifest.json").is_file()


# ---------------------------------------------------------------- undo
def undo_req(client, source, folder="engineering-standards", confirm=True):
    return client.post(UNDO, json={"source": source, "folder_name": folder, "confirm": confirm})


def applied(client, connected, **opts):
    p = issue(client, connected, **opts)
    assert apply_req(client, connected, p, **opts).status_code == 201
    return p


def test_undo_restores_the_project_exactly(client, connected, repo):
    before = content_snapshot(repo)
    applied(client, connected, pointer_files=["CLAUDE.md", "AGENTS.md"])
    assert undo_req(client, connected, confirm=False).status_code == 422
    r = undo_req(client, connected)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["folder_removed"] and out["kept"] == [] and len(out["removed"]) == 10
    assert content_snapshot(repo) == before  # names and bytes; directory mtimes legitimately differ


def test_undo_leaves_edited_and_extra_files(client, connected, repo):
    applied(client, connected, pointer_files=["CLAUDE.md"])
    folder = repo / "engineering-standards"
    (folder / "README.md").write_text("edited by the owner\n")
    (folder / "notes.txt").write_text("extra\n")
    (repo / "CLAUDE.md").write_text("edited pointer\n")
    out = undo_req(client, connected).json()
    kept = {k["path"] for k in out["kept"]}
    assert kept == {
        "engineering-standards/README.md",
        "engineering-standards/notes.txt",
        "CLAUDE.md",
    }
    assert not out["folder_removed"]
    assert (folder / "README.md").read_text() == "edited by the owner\n"
    assert (folder / "notes.txt").exists() and (
        repo / "CLAUDE.md"
    ).read_text() == "edited pointer\n"
    assert not (folder / "AGENT_INSTRUCTIONS.md").exists()
    assert (folder / "manifest.json").exists()  # kept so the undo can be repeated


def test_undo_reports_missing_files(client, connected, repo):
    applied(client, connected)
    (repo / "engineering-standards" / "collaboration.md").unlink()
    out = undo_req(client, connected).json()
    assert out["missing"] == ["engineering-standards/collaboration.md"] and out["folder_removed"]


def test_undo_never_follows_a_symlink_in_place_of_a_file(client, connected, repo, tmp_path):
    applied(client, connected)
    victim = tmp_path / "victim.md"
    victim.write_text("keep me\n")
    link = repo / "engineering-standards" / "README.md"
    link.unlink()
    os.symlink(victim, link)
    out = undo_req(client, connected).json()
    assert victim.read_text() == "keep me\n" and os.path.islink(link)
    assert "engineering-standards/README.md" in {k["path"] for k in out["kept"]}


def test_undo_refuses_a_symlinked_folder(client, connected, repo, tmp_path):
    applied(client, connected)
    real = repo / "engineering-standards"
    moved = tmp_path / "moved"
    real.rename(moved)
    os.symlink(moved, real)
    r = undo_req(client, connected)
    assert r.status_code == 422 and len(os.listdir(moved)) == 9


def test_undo_with_no_folder_or_a_bad_name(client, connected, repo):
    assert undo_req(client, connected).status_code == 404
    for name in ("../x", "/etc", "a/b", ".."):
        assert undo_req(client, connected, folder=name).status_code == 422


def _manifest_path(repo):
    return repo / "engineering-standards" / "manifest.json"


@pytest.mark.parametrize(
    "kind",
    [
        "missing",
        "not_json",
        "wrong_kind",
        "outside",
        "absolute",
        "pointer_like",
        "sneaky_manifest",
        "bad_hash",
        "empty",
        "dup",
        "wrong_folder",
    ],
)
def test_undo_refuses_missing_malformed_or_hostile_manifests(
    client, connected, repo, tmp_path, kind
):
    applied(client, connected)
    m = _manifest_path(repo)
    data = json.loads(m.read_text())
    good = data["files"][0]
    victim = tmp_path / "victim.txt"
    victim.write_text("victim\n")
    vsha = hashlib.sha256(victim.read_bytes()).hexdigest()
    if kind == "missing":
        m.unlink()
    elif kind == "not_json":
        m.write_text("{nope")
    else:
        if kind == "wrong_kind":
            data["kind"] = "other"
        elif kind == "outside":
            data["files"].append({"path": "engineering-standards/../src/app/a.py", "sha256": vsha})
        elif kind == "absolute":
            data["files"].append({"path": str(victim), "sha256": vsha})
        elif kind == "pointer_like":
            data["files"].append({"path": "README.md", "sha256": vsha})
        elif kind == "sneaky_manifest":
            data["files"].append({"path": "engineering-standards/manifest.json", "sha256": vsha})
        elif kind == "bad_hash":
            data["files"][0] = {"path": good["path"], "sha256": "xyz"}
        elif kind == "empty":
            data["files"] = []
        elif kind == "dup":
            data["files"].append(good)
        elif kind == "wrong_folder":
            data["folder"] = "elsewhere"
        m.write_text(json.dumps(data))
    before = tree_hash(repo)
    r = undo_req(client, connected)
    assert r.status_code == 422 and r.json()["error"]["code"] == "manifest_invalid"
    assert tree_hash(repo) == before and victim.read_text() == "victim\n"


def test_undo_twice_and_reapply_after_undo(client, connected, repo):
    applied(client, connected)
    assert undo_req(client, connected).status_code == 200
    assert undo_req(client, connected).status_code == 404
    p = issue(client, connected)
    assert apply_req(client, connected, p).status_code == 201


# ---------------------------------------------------------------- audit and guard
def test_apply_and_undo_are_logged_without_contents(client, connected, repo, caplog):
    import logging

    ap.audit.disabled = (
        False  # Alembic's fileConfig in the session fixture disables existing loggers
    )
    with caplog.at_level(logging.INFO, logger="app.audit.standards"):
        applied(client, connected)
        undo_req(client, connected)
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert (
        "standards_apply" in text and "standards_undo" in text and "engineering-standards" in text
    )
    assert (
        "AGENT_INSTRUCTIONS" not in text and "Read this first" not in text and str(repo) not in text
    )


@pytest.mark.parametrize("path", [APPLY, UNDO])
def test_guard_on_apply_and_undo(client, connected, repo, path):
    before = tree_hash(repo)
    payload = {
        "source": connected,
        "folder_name": "x",
        "confirm": True,
        "confirmation_token": "t" * 20,
    }
    assert client.post(path, json=payload, headers={"host": "attacker.example"}).status_code == 403
    r = client.post(path, json=payload, headers={"origin": "http://evil.example"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "origin_not_allowed"
    ct = {"content-type": "application/x-www-form-urlencoded"}
    assert client.post(path, content="source=1", headers=ct).status_code == 415
    assert (
        client.post(path, content="{}", headers={"content-type": "text/plain"}).status_code == 415
    )
    allowed = client.post(path, json=payload, headers={"origin": "http://localhost:3010"})
    assert allowed.status_code not in (403, 415)
    assert client.get(path).status_code == 405
    assert tree_hash(repo) == before
