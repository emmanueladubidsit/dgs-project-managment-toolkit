"""Local folder source (ADR 0015): path validation, in-place reading, no execution, opt-in AI
and endpoint locality. No test touches the network."""

import json
import os
import subprocess
from pathlib import Path

import httpx
import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.errors import AppError
from app.models.repo_analysis import RepoAnalysis, RepoCodeGraph
from app.services import repo_analyzer as svc
from app.services.ai import provider as provider_mod
from app.services.ai.locality import endpoint_host, is_local_endpoint
from app.services.repo_analyzer import local
from app.services.repo_analyzer.ai_gate import AI_NOT_ALLOWED, ai_notice
from app.services.repo_analyzer.url import RepoAnalyzerError
from tests import review_fixtures as rf


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def repo():
    root = rf.build()
    yield root
    rf.remove(root)


def run_local(db, root: Path, allow_ai: bool = False) -> RepoAnalysis:
    row = svc.create_local_analysis(db, str(root), allow_ai)
    svc.run_analysis(row.id)
    db.expire_all()
    return db.get(RepoAnalysis, row.id)


def stored_text(db, row: RepoAnalysis) -> str:
    graph = db.query(RepoCodeGraph).filter_by(analysis_id=row.id).one()
    return json.dumps(
        [row.facts, row.sections, row.integration_hints, row.prompt_pack, row.error, row.review,
         row.url, row.owner, row.repo, row.source_label, graph.graph, graph.ai, graph.stats,
         graph.quests, graph.quiz],
        default=str,
    )  # fmt: skip


# ------------------------------------------------------------------ path validation
def test_validation_accepts_a_project_folder(repo):
    assert local.validate_folder(str(repo)) == repo.resolve()
    assert local.folder_label(repo.resolve()) == repo.name


@pytest.mark.parametrize(
    "raw",
    [
        "/", str(Path.home()), "~", "/Users", "/etc", "/usr/bin", "/System", "/Library",
        "/private/var", "/bin", "/Applications", "", "   ", "relative/dir", "nonexistent",
        "/definitely/not/a/real/folder", "bad\x00path",
    ],
)  # fmt: skip
def test_validation_refuses_unsafe_paths(raw):
    with pytest.raises(RepoAnalyzerError):
        local.validate_folder(raw)


def test_validation_refuses_a_file_a_missing_folder_and_traversal(repo):
    # M3: one generic message, so the answer is not a file-system oracle
    with pytest.raises(RepoAnalyzerError, match="cannot be used"):
        local.validate_folder(str(repo / "README.md"))
    with pytest.raises(RepoAnalyzerError, match="cannot be used"):
        local.validate_folder(str(repo / "nope"))
    up = "/".join([".."] * 40)
    with pytest.raises(RepoAnalyzerError):
        local.validate_folder(f"{repo}/{up}/etc")  # resolves to /etc, a system area
    with pytest.raises(RepoAnalyzerError):
        local.validate_folder(f"{repo}/{up}")  # resolves to /


def test_validation_resolves_symlinks_so_an_escape_into_a_system_area_is_refused(repo):
    (repo / "to_etc").symlink_to("/etc", target_is_directory=True)
    (repo / "to_home").symlink_to(Path.home(), target_is_directory=True)
    (repo / "to_self").symlink_to(repo / "app", target_is_directory=True)
    for link in ("to_etc", "to_home"):
        with pytest.raises(RepoAnalyzerError):
            local.validate_folder(str(repo / link))
    # a link to an allowed folder is accepted, and the REAL path is what gets used
    assert local.validate_folder(str(repo / "to_self")) == (repo / "app").resolve()


def test_create_rejects_bad_paths_with_a_field_error(db, client):
    r = client.post("/api/repo-analyses", json={"source": "local", "path": "/etc"})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "path"
    assert client.post("/api/repo-analyses", json={"source": "local"}).status_code == 422
    both = {"source": "local", "path": "/x", "url": "https://github.com/a/b"}
    assert client.post("/api/repo-analyses", json=both).status_code == 422
    stray = {"url": "https://github.com/a/b", "allow_ai": True}
    assert client.post("/api/repo-analyses", json=stray).status_code == 422
    assert db.query(RepoAnalysis).count() == 0


# ------------------------------------------------------------------ read in place
def snapshot(root: Path) -> dict:
    out = {}
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            p = Path(dirpath) / name
            st = p.lstat()
            out[str(p.relative_to(root))] = (st.st_mtime_ns, st.st_size, st.st_mode)
    return out


def test_folder_is_read_in_place_and_never_modified(db, repo):
    before, listing = snapshot(repo), sorted(os.listdir(repo))
    row = run_local(db, repo)
    assert row.status == "done", row.error
    assert snapshot(repo) == before  # same files, mtimes, sizes and modes (incl. .git)
    assert sorted(os.listdir(repo)) == listing  # nothing created inside it
    assert not (Path(get_settings().repo_analyzer_workdir).expanduser() / "repo").exists()


def test_git_commit_and_uncommitted_flag_are_recorded_without_author_names(db, repo):
    row = run_local(db, repo)
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True,
                         text=True, check=True).stdout.strip()  # fmt: skip
    assert row.commit_sha == sha
    assert row.facts["source"]["git"] == {"commit": sha, "uncommitted_changes": False}
    assert "t@example.invalid" not in stored_text(db, row)
    (repo / "app" / "lonely.py").write_text("def changed():\n    return 2\n")
    db.expunge_all()
    again = run_local(db, repo)
    assert again.facts["source"]["git"]["uncommitted_changes"] is True


def test_folder_without_git_has_no_commit(db):
    root = rf.build(git=False)
    try:
        row = run_local(db, root)
        assert row.commit_sha is None
        assert row.facts["source"]["git"] is None
        assert row.facts["source"]["snapshot_date"]
    finally:
        rf.remove(root)


def test_risky_git_config_skips_the_status_command(repo):
    with (repo / ".git" / "config").open("a") as fh:
        fh.write('\n[filter "x"]\n\tclean = echo hacked\n')
    info = local.git_info(repo)
    assert info["commit"] and info["uncommitted_changes"] is None


def test_only_fixed_read_only_git_commands_are_ever_spawned(db, repo, monkeypatch):
    spawned: list[list[str]] = []
    real_popen = subprocess.Popen  # subprocess.run/call/check_output all go through Popen

    def spy_popen(cmd, *a, **kw):
        spawned.append(list(cmd))
        return real_popen(cmd, *a, **kw)

    def forbidden(*_a, **_kw):
        raise AssertionError("a shell command must never be started")

    monkeypatch.setattr(subprocess, "Popen", spy_popen)
    monkeypatch.setattr(os, "system", forbidden)
    monkeypatch.setattr(os, "popen", forbidden)
    row = run_local(db, repo)
    assert row.status == "done", row.error
    assert spawned, "the git commands should have run"
    for cmd in spawned:
        assert cmd[0] == "git"
        assert cmd[cmd.index("-C") + 2] in {"rev-parse", "status"}
        assert "core.hooksPath=/dev/null" in cmd and "core.fsmonitor=false" in cmd
        assert "--no-optional-locks" in cmd
    assert len(spawned) == 2  # rev-parse and status, nothing else


def test_git_command_builder_refuses_other_subcommands(repo):
    for sub in ("log", "show", "checkout", "config", "fetch", "clone", "diff"):
        with pytest.raises(ValueError, match="fixed read-only"):
            local.git_command(repo, sub)


def test_symlinks_and_secret_files_are_never_read(db, tmp_path):
    outside = rf.ROOT / "outside_for_links"
    outside.mkdir(parents=True, exist_ok=True)
    (outside / "leak.py").write_text(f"def {rf.OUTSIDE_MARKER}():\n    return 1\n")
    root = rf.build(extra={})
    try:
        (root / "app" / "leak.py").symlink_to(outside / "leak.py")
        (root / "linkdir").symlink_to(outside, target_is_directory=True)
        row = run_local(db, root)
        text = stored_text(db, row)
        assert rf.OUTSIDE_MARKER not in text
        for marker in (rf.ENV_MARKER, rf.KEY_MARKER, rf.CRED_MARKER, rf.BODY_MARKER):
            assert marker not in text
        assert row.facts["symlinks_skipped"] >= 2
    finally:
        rf.remove(root)
        rf.remove(outside)


def test_a_folder_removed_before_the_run_fails_safely(db, repo):
    row = svc.create_local_analysis(db, str(repo), False)
    rf.remove(repo)
    svc.run_analysis(row.id)
    db.expire_all()
    row = db.get(RepoAnalysis, row.id)
    assert row.status == "failed" and "cannot be used" in row.error
    assert str(repo) not in row.error


# ------------------------------------------------------------------ privacy of the path
def test_only_the_display_name_is_listed_but_detail_shows_the_path(client, repo, monkeypatch):
    monkeypatch.setattr(svc, "start_in_background", lambda _id: None)  # no background run
    created = client.post("/api/repo-analyses", json={"source": "local", "path": str(repo)})
    assert created.status_code == 202, created.text
    body = created.json()
    assert body["source_kind"] == "local" and body["source_label"] == repo.name
    assert body["local_path"] == str(repo.resolve())
    assert body["ai_consent"] is False and body["review_status"] in {"pending", "ready"}
    listed = client.get("/api/repo-analyses").json()
    assert listed[0]["source_label"] == repo.name
    assert str(repo.parent) not in json.dumps(listed)
    assert "local_path" not in listed[0]
    detail = client.get(f"/api/repo-analyses/{body['id']}").json()
    assert detail["local_path"] == str(repo.resolve())


def test_one_analysis_at_a_time_still_applies(db, repo):
    first = svc.create_local_analysis(db, str(repo), False)
    with pytest.raises(AppError) as e:
        svc.create_local_analysis(db, str(repo), False)
    assert e.value.status_code == 409 and e.value.code == "analysis_running"
    with pytest.raises(AppError) as e2:
        svc.create_analysis(db, "https://github.com/a/b")
    assert e2.value.code == "analysis_running"
    assert first.status == "queued"


# ------------------------------------------------------------------ AI: opt-in per run
class FakeLLM:
    def __init__(self, reply: str = "{}"):
        self.reply = reply
        self.prompts: list[str] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.prompts.append(json.dumps(body["messages"]))
        return httpx.Response(200, json={"choices": [{"message": {"content": self.reply}}]})


def connect_ai(
    client, monkeypatch, base_url="http://localhost:11434/v1", reply: str = "{}"
) -> FakeLLM:
    fake = FakeLLM(reply)
    real = httpx.Client
    monkeypatch.setattr(
        provider_mod.httpx, "Client",
        lambda **kw: real(transport=httpx.MockTransport(fake.handler), **kw),
    )  # fmt: skip
    r = client.put(
        "/api/ai/settings",
        json={"provider": "openai_compatible", "preset": "custom", "base_url": base_url,
              "model": "m"},
    )  # fmt: skip
    assert r.status_code == 200, r.text
    return fake


def test_local_analysis_makes_no_ai_call_by_default(client, db, repo, monkeypatch):
    fake = connect_ai(client, monkeypatch)
    row = run_local(db, repo)  # allow_ai False
    assert row.status == "done", row.error
    assert fake.prompts == []
    for section in row.sections.values():
        assert section == {"text": AI_NOT_ALLOWED, "source": "unavailable"}
    graph = db.query(RepoCodeGraph).filter_by(analysis_id=row.id).one()
    assert graph.ai["status"] == "unavailable" and graph.ai["items"]
    assert {i["text"] for i in graph.ai["items"].values()} == {AI_NOT_ALLOWED}
    assert row.review["commentary"]["text"] == AI_NOT_ALLOWED
    assert row.review["method"]["ai_allowed"] is False
    assert row.review_status == "ready" and row.review["findings"]  # review unchanged


def test_allowed_local_run_uses_the_ai_without_bodies_or_readme_text(client, db, repo, monkeypatch):
    fake = connect_ai(client, monkeypatch)
    row = run_local(db, repo, allow_ai=True)
    assert row.status == "done", row.error
    assert fake.prompts, "AI was allowed, so prompts are expected"
    joined = " ".join(fake.prompts)
    for marker in rf.ALL_MARKERS:
        assert marker not in joined
    assert "public GitHub repository" not in joined  # the local prompt is worded generically
    assert "README excerpt" not in joined and "manifest pyproject" not in joined
    assert row.review["method"]["ai_mode"] == "local"


def test_remote_endpoint_is_named_in_the_create_response(client, monkeypatch, repo):
    monkeypatch.setattr(svc, "start_in_background", lambda _id: None)  # no background run
    connect_ai(client, monkeypatch, "https://api.example-llm.invalid/v1")
    r = client.post("/api/repo-analyses",
                    json={"source": "local", "path": str(repo), "allow_ai": True})  # fmt: skip
    assert r.status_code == 202, r.text
    notice = r.json()["ai_notice"]
    assert notice["allowed"] and notice["remote"] and notice["mode"] == "remote"
    assert notice["host"] == "api.example-llm.invalid"
    assert "api.example-llm.invalid" in notice["message"]
    assert "never code bodies" in notice["sends"]


def test_loopback_endpoint_needs_no_extra_confirmation(client, monkeypatch, db):
    connect_ai(client, monkeypatch, "http://127.0.0.1:11434/v1")
    n = ai_notice(db, True)
    assert n["mode"] == "local" and n["remote"] is False and n["host"] == "127.0.0.1"
    assert ai_notice(db, False)["mode"] == "off"


def test_copy_and_paste_and_disabled_modes(client, db):
    assert client.put("/api/ai/settings", json={"provider": "manual"}).status_code == 200
    assert ai_notice(db, True)["mode"] == "manual"
    assert client.put("/api/ai/settings", json={"provider": "disabled"}).status_code == 200
    assert ai_notice(db, True)["mode"] == "disabled"


# ------------------------------------------------------------------ endpoint locality
@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:11434/v1", "http://LOCALHOST/v1", "https://localhost:8443",
        "http://127.0.0.1:1234/v1", "http://127.1.2.3/v1", "http://[::1]:11434/v1",
        "http://localhost./v1", "http://[::ffff:127.0.0.1]/v1",
    ],
)  # fmt: skip
def test_loopback_endpoints_are_local(url):
    assert is_local_endpoint(url) is True


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost.evil.com/v1", "http://127.0.0.1.evil.com/v1",
        "http://evil.com/localhost", "http://evil.com#@localhost", "http://evil.com?x=localhost",
        "http://localhost@evil.com/v1", "http://127.0.0.1@evil.com", "http://localhost:80@evil.com",
        "http://evil.com\\@127.0.0.1",
        "http://notlocalhost/v1", "http://0.0.0.0:11434/v1", "http://128.0.0.1",
        "http://[::2]/v1", "ftp://localhost/v1", "localhost:11434", "//localhost/v1", "",
        "http://localhost:99999999/v1", "http://127.0.0.1 .evil.com", "https://api.groq.com/openai/v1",
        "http://10.0.0.5:11434", None,
    ],
)  # fmt: skip
def test_tricky_hosts_are_remote(url):
    assert is_local_endpoint(url) is False


def test_endpoint_host_returns_the_real_host():
    assert endpoint_host("http://localhost@evil.com/x") == "evil.com"
    assert endpoint_host("https://API.Example.com:8443/v1") == "api.example.com"
    assert endpoint_host("http://localhost.evil.com") == "localhost.evil.com"
    assert endpoint_host("not a url") is None


def test_settings_endpoint_uses_the_same_locality_rule(client):
    r = client.put("/api/ai/settings", json={"provider": "openai_compatible",
                   "base_url": "http://localhost.evil.com/v1", "model": "m"})  # fmt: skip
    assert r.status_code == 200
    assert client.get("/api/ai/status").json()["is_local"] is False
