"""The request guard is global: every /api route and method is covered, with a short, explicit
list of documented exemptions (docs/SECURITY_AND_PRIVACY.md). Routes are discovered from the
app, so a new route is covered automatically and a new unguarded one fails here."""

import re
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import mcp_server
from app.api import request_guard
from app.config import get_settings
from app.main import app

ID = "00000000-0000-0000-0000-000000000001"
STATE_CHANGING = {"POST", "PUT", "PATCH", "DELETE"}
METHODS = STATE_CHANGING | {"GET"}


def _fill(path: str) -> str:
    return re.sub(r"\{[^}]+\}", ID, path)


def _routes() -> list[tuple[str, str]]:
    """Every (method, path) the app serves under /api, read from its OpenAPI schema (FastAPI
    wraps included routers, so `app.routes` no longer lists them directly)."""
    out = []
    for path, ops in app.openapi()["paths"].items():
        if path.startswith("/api"):
            out += [(m.upper(), _fill(path)) for m in ops if m.upper() in METHODS]
    return sorted(out)


ROUTES = _routes()
WRITE = [(m, p) for m, p in ROUTES if m in STATE_CHANGING]
READ = [(m, p) for m, p in ROUTES if m not in STATE_CHANGING]
EXTENSION = {
    ("POST", "/api/clips"),
    ("POST", f"/api/projects/{ID}/files/preview"),
    ("POST", f"/api/projects/{ID}/files/write"),
}
MULTIPART = {
    ("POST", "/api/voice/notes"),
    ("POST", "/api/image-prompt/extract"),
    ("POST", "/api/design-images"),
}
HOOK = {("POST", "/api/claude/events")}
JSON_ROUTES = [(m, p) for m, p in WRITE if (m, p) not in MULTIPART | HOOK]


@pytest.fixture(autouse=True)
def _default_settings(monkeypatch):
    """Run against the code defaults, whatever a developer's local backend/.env overrides."""
    cfg = get_settings()
    monkeypatch.setattr(cfg, "cors_origins", type(cfg).model_fields["cors_origins"].default)
    monkeypatch.setattr(cfg, "allowed_hosts", type(cfg).model_fields["allowed_hosts"].default)


def test_the_defaults_allow_both_loopback_names_of_the_web_origin():
    cfg = get_settings()
    assert cfg.cors_origin_list == ["http://localhost:3010", "http://127.0.0.1:3010"]
    assert {"localhost", "127.0.0.1", "[::1]"} <= set(cfg.allowed_host_list)


def _refused(r, status, code):
    return r.status_code == status and r.json()["error"]["code"] == code


def test_the_route_discovery_finds_the_api():
    assert len(ROUTES) > 100 and len(WRITE) > 40
    assert EXTENSION <= set(WRITE) and MULTIPART <= set(WRITE) and HOOK <= set(WRITE)


def test_the_guard_is_installed_app_wide_not_per_router():
    assert any(m.cls is request_guard.RequestGuardMiddleware for m in app.user_middleware)
    source = Path(request_guard.__file__).parent.glob("*.py")
    assert not [f.name for f in source if "Depends(local_request_only)" in f.read_text()]


def test_every_route_in_the_source_is_in_the_discovered_list():
    """If a route is hidden from OpenAPI the introspection would miss it; count decorators."""
    decorated = sum(
        len(re.findall(r"^@router\.(get|post|put|patch|delete)\(", f.read_text(), re.M))
        for f in Path(request_guard.__file__).parent.glob("*.py")
    )
    assert len(ROUTES) >= decorated - 1  # +/- the /api/health style duplicates; never fewer


def test_a_new_unguarded_style_route_is_covered_automatically():
    fresh = FastAPI()
    fresh.add_middleware(request_guard.RequestGuardMiddleware)

    @fresh.post("/api/brand-new")
    def brand_new():
        return {"ok": True}

    c = TestClient(fresh, base_url="http://localhost")
    assert c.post("/api/brand-new", json={}).status_code == 200
    assert c.post("/api/brand-new", json={}, headers={"host": "evil.example"}).status_code == 403
    assert c.post("/api/brand-new", json={}, headers={"origin": "http://evil"}).status_code == 403
    assert c.post("/api/brand-new", content="x").status_code == 415


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_a_forged_host_is_refused_on_every_route_and_method(client, method, path):
    r = client.request(method, path, headers={"host": "attacker.example:8010"}, json={})
    assert _refused(r, 403, "host_not_allowed")


@pytest.mark.parametrize("host", ["localhost.evil.example", "127.0.0.1.evil.example", "[::2]"])
def test_look_alike_hosts_are_refused_on_the_health_route(client, host):
    assert client.get("/api/health", headers={"host": host}).status_code == 403


@pytest.mark.parametrize(
    "host", ["localhost:8010", "127.0.0.1:8010", "[::1]:8010", "host.docker.internal:8010"]
)
def test_local_hosts_reach_the_health_route(client, host):
    assert client.get("/api/health", headers={"host": host}).status_code == 200


def test_the_host_list_is_a_setting_and_nothing_else_is_exempt(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "allowed_hosts", "localhost,api")
    assert client.get("/api/health", headers={"host": "api:8010"}).status_code == 200
    assert client.get("/api/health", headers={"host": "127.0.0.1"}).status_code == 403


@pytest.mark.parametrize(("method", "path"), WRITE)
@pytest.mark.parametrize("origin", ["http://evil.example", "null", "http://localhost:3011"])
def test_a_foreign_origin_is_refused_on_every_state_changing_route(client, method, path, origin):
    r = client.request(method, path, headers={"origin": origin}, json={})
    assert _refused(r, 403, "origin_not_allowed")


@pytest.mark.parametrize(("method", "path"), WRITE)
@pytest.mark.parametrize("origin", ["http://localhost:3010", "http://127.0.0.1:3010"])
def test_the_web_origins_are_accepted_by_default(client, method, path, origin):
    r = client.request(method, path, headers={"origin": origin}, json={})
    assert r.status_code not in (403, 415) or r.json()["error"]["code"] not in {
        "origin_not_allowed", "host_not_allowed", "unsupported_media_type"
    }  # fmt: skip


@pytest.mark.parametrize(("method", "path"), WRITE)
def test_an_extension_origin_alone_is_refused_everywhere(client, method, path):
    for origin in ("chrome-extension://abcdef", "moz-extension://1234"):
        r = client.request(method, path, headers={"origin": origin}, json={})
        assert _refused(r, 403, "origin_not_allowed")  # no token sent


@pytest.mark.parametrize(("method", "path"), [r for r in WRITE if r not in EXTENSION])
def test_an_extension_origin_with_a_token_is_still_refused_off_the_extension_routes(
    client, method, path
):
    r = client.request(
        method,
        path,
        headers={"origin": "chrome-extension://abcdef", "x-workspace-token": "anything"},
        json={},
    )
    assert _refused(r, 403, "origin_not_allowed")


def _token(client) -> str:
    return client.get("/api/claude/setup").json()["token"]


@pytest.mark.parametrize(("method", "path"), sorted(EXTENSION))
@pytest.mark.parametrize("origin", ["chrome-extension://abcdef", "moz-extension://1234"])
def test_the_extension_routes_accept_an_extension_origin_with_a_valid_token(
    client, method, path, origin
):
    h = {"origin": origin, "x-workspace-token": _token(client)}
    r = client.request(method, path, headers=h, json={})
    assert r.status_code not in (401, 403, 415)  # reached the route (validation/404 follows)


@pytest.mark.parametrize(("method", "path"), sorted(EXTENSION))
def test_the_extension_routes_still_refuse_a_wrong_or_missing_token_themselves(
    client, method, path
):
    origin = {"origin": "chrome-extension://abcdef"}
    bad = client.request(method, path, headers={**origin, "x-workspace-token": "wrong"}, json={})
    assert bad.status_code == 401 and bad.json()["error"]["code"] == "invalid_token"
    no_origin = client.request(method, path, json={})  # curl-style, no token
    assert no_origin.status_code == 401


def test_a_foreign_web_origin_is_not_helped_by_a_valid_token(client):
    h = {"origin": "http://evil.example", "x-workspace-token": _token(client)}
    assert client.post("/api/clips", headers=h, json={}).status_code == 403


@pytest.mark.parametrize(("method", "path"), JSON_ROUTES)
@pytest.mark.parametrize(
    "ctype", ["text/plain", "application/x-www-form-urlencoded", "multipart/form-data", None]
)
def test_a_non_json_body_is_refused_on_every_json_route(client, method, path, ctype):
    headers = {"content-type": ctype} if ctype else {}
    r = client.request(method, path, content=b'{"a": 1}', headers=headers)
    assert _refused(r, 415, "unsupported_media_type")


@pytest.mark.parametrize(("method", "path"), JSON_ROUTES)
def test_json_without_an_origin_header_still_reaches_the_route(client, method, path):
    r = client.request(method, path, json={})
    assert r.status_code != 403 or r.json()["error"]["code"] not in {
        "origin_not_allowed", "host_not_allowed"
    }  # fmt: skip
    assert r.status_code != 415
    r = client.request(
        method, path, content=b"{}", headers={"content-type": "application/json; charset=utf-8"}
    )
    assert r.status_code != 415


@pytest.mark.parametrize(("method", "path"), READ)
def test_get_routes_ignore_origin_and_content_type_rules(client, method, path):
    r = client.request(
        method,
        path,
        headers={"origin": "http://evil.example", "content-type": "text/plain"},
    )
    if path.startswith("/api/repo-analyses"):
        assert r.status_code == 403  # analyzer keeps its stricter every-method Origin check
    else:
        assert r.status_code not in (403, 415)


def test_a_get_without_a_body_needs_no_content_type(client):
    assert client.get("/api/projects").status_code == 200


# ------------------------------------------------------------------ documented exemptions
def test_the_voice_upload_accepts_multipart_only(client):
    files = {"audio": ("a.webm", b"x", "audio/webm")}
    r = client.post("/api/voice/notes", files=files, data={"title": "t"})
    assert r.status_code not in (403, 415)
    for ctype in ("text/plain", "application/x-www-form-urlencoded"):
        r = client.post("/api/voice/notes", content=b"abc", headers={"content-type": ctype})
        assert _refused(r, 415, "unsupported_media_type")
    r = client.post("/api/voice/notes", files=files, headers={"origin": "http://evil.example"})
    assert _refused(r, 403, "origin_not_allowed")


def test_the_multipart_exemption_does_not_leak_to_other_routes(client):
    r = client.post("/api/projects", files={"a": ("a.txt", b"x", "text/plain")})
    assert _refused(r, 415, "unsupported_media_type")


def test_the_hook_endpoint_accepts_any_content_type_with_a_token_and_no_origin(client):
    payload = b'{"hook_event_name": "Stop", "session_id": "s"}'
    h = {"x-workspace-token": _token(client), "x-claude-project-dir": "/tmp/nowhere"}
    for headers in (h, {**h, "content-type": "application/x-www-form-urlencoded"}):
        r = client.post("/api/claude/events", content=payload, headers=headers)
        assert r.status_code not in (401, 403, 415)


def test_the_hook_endpoint_is_still_refused_without_or_with_a_wrong_token(client):
    payload = b"{}"
    no_token = client.post("/api/claude/events", content=payload)  # no type, no token
    assert _refused(no_token, 415, "unsupported_media_type")
    for headers in (
        {"x-workspace-token": "wrong"},
        {"x-workspace-token": "wrong", "content-type": "application/json"},
        {"content-type": "application/json"},
    ):
        r = client.post("/api/claude/events", content=payload, headers=headers)
        assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_token"


def test_the_hook_endpoint_refuses_a_web_page_even_with_a_token(client):
    h = {"x-workspace-token": _token(client), "origin": "http://evil.example"}
    r = client.post("/api/claude/events", content=b"{}", headers=h)
    assert _refused(r, 403, "origin_not_allowed")


def test_the_installed_hook_command_sends_json_and_passes_the_guard(client):
    cmd = client.get("/api/claude/setup").json()["hook_settings"]["hooks"]["Stop"][0]["hooks"][0][
        "command"
    ]
    assert "Content-Type: application/json" in cmd and "X-Workspace-Token" in cmd
    assert "127.0.0.1:8010" in cmd and "Origin" not in cmd  # curl sends no Origin
    c = TestClient(app, base_url="http://127.0.0.1:8010")  # Host exactly as curl would send
    r = c.post(
        "/api/claude/events",
        content=b'{"hook_event_name": "Stop"}',
        headers={
            "content-type": "application/json",
            "x-workspace-token": _token(client),
            "x-claude-project-dir": "/tmp/nowhere",
        },
    )
    assert r.status_code not in (401, 403, 415)


def test_the_documented_exemptions_are_exactly_these():
    listed = {(m, p.pattern) for m, p, _ in request_guard.CONTENT_TYPE_EXEMPTIONS}
    assert listed == {
        ("POST", r"^/api/voice/notes/?$"),
        ("POST", r"^/api/claude/events/?$"),
        ("POST", r"^/api/image-prompt/extract/?$"),
        ("POST", r"^/api/design-images/?$"),
    }
    assert len(request_guard.EXTENSION_ROUTES) == 3


# ------------------------------------------------------------------ MCP server
def test_the_mcp_servers_http_calls_pass_the_guard(client, monkeypatch):
    seen: list[str] = []  # error codes ("" when none)

    class Recording:
        def __init__(self, **_):
            self.c = TestClient(app, base_url="http://127.0.0.1:8010")

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def request(self, method, url, **kw):
            r = self.c.request(method, url, **kw)
            seen.append(r.json().get("error", {}).get("code", ""))
            return r

    monkeypatch.setattr(mcp_server, "TOKEN", _token(client))
    monkeypatch.setattr(mcp_server.httpx, "Client", Recording)
    mcp_server._call("GET", "/claude/context", params={"project_dir": "/tmp/nowhere"})
    mcp_server._call("POST", "/claude/report", json={"project_dir": "/tmp/nowhere", "task": "x"})
    guard_codes = {"host_not_allowed", "origin_not_allowed", "unsupported_media_type"}
    assert len(seen) == 2 and not guard_codes & set(seen), seen  # route errors are fine
