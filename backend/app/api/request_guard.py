"""Request guard for the whole API (browser-borne attacks on a local API).

The API has no sign-in and listens on localhost, so a web page the user visits could try to
reach it two ways: a cross-site request from the browser (CSRF) or a DNS-rebinding page whose
host name is switched to 127.0.0.1. One pure-ASGI middleware, added once in `app/main.py`,
covers every HTTP request (all `/api` routes including health, plus `/docs`):

  1. Host: the header must name this computer (`settings.allowed_hosts`), any port. No
     exemptions; this is what defeats DNS rebinding.                      -> 403 host_not_allowed
  2. Origin: on POST/PUT/PATCH/DELETE, when an Origin header is present it must be one of
     `settings.cors_origins`. The browser-extension routes (EXTENSION_ROUTES) also accept a
     `chrome-extension://` or `moz-extension://` origin, but only with an X-Workspace-Token
     header; the route's own token check stays authoritative. Requests with no Origin
     (curl, the MCP server, Claude hooks) pass: browsers always send Origin on cross-site
     POSTs. The repository analyzer routes keep their stricter rule of checking every method.
                                                                          -> 403 origin_not_allowed
  3. Content-Type: a POST/PUT/PATCH/DELETE that carries a body must be `application/json`
     (a cross-site form or text/plain request cannot set it without a CORS pre-flight),
     except the explicit CONTENT_TYPE_EXEMPTIONS below.       -> 415 unsupported_media_type

The two image uploads (`/api/image-prompt/extract` and `/api/design-images`) take multipart and are
capped at 11 MB of body.
Every exemption is listed here and in docs/SECURITY_AND_PRIVACY.md; there is no blanket one.
Missing or wrong tokens on exempt routes are still refused by the route (401)."""

import json
import re

from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import get_settings

STATE_CHANGING = {"POST", "PUT", "PATCH", "DELETE"}
EXTENSION_SCHEMES = ("chrome-extension://", "moz-extension://")
STRICT_ORIGIN_PREFIX = "/api/repo-analyses"  # analyzer: Origin checked on every method

# Routes the "Keep to DGS" browser extension calls (ADR 0011); all need X-Workspace-Token.
EXTENSION_ROUTES: tuple[tuple[str, re.Pattern], ...] = (
    ("POST", re.compile(r"^/api/clips/?$")),
    ("POST", re.compile(r"^/api/projects/[^/]+/files/preview/?$")),
    ("POST", re.compile(r"^/api/projects/[^/]+/files/write/?$")),
)

# (method, path pattern) -> permitted content types; None = any content type (token required).
CONTENT_TYPE_EXEMPTIONS: tuple[tuple[str, re.Pattern, frozenset[str] | None], ...] = (
    ("POST", re.compile(r"^/api/voice/notes/?$"), frozenset({"multipart/form-data"})),
    ("POST", re.compile(r"^/api/claude/events/?$"), None),
    # Image to prompt (ADR 0016): one upload route; Host/Origin checks above still apply.
    ("POST", re.compile(r"^/api/image-prompt/extract/?$"), frozenset({"multipart/form-data"})),
    # Design document pictures (ADR 0017, slice 2c): the upload only; /purge and the rest are JSON.
    ("POST", re.compile(r"^/api/design-images/?$"), frozenset({"multipart/form-data"})),
)

# Largest request body accepted on the image upload routes (10 MB image + form overhead).
IMAGE_UPLOAD_ROUTE = re.compile(r"^/api/(?:image-prompt/extract|design-images)/?$")
IMAGE_UPLOAD_MAX_BODY = 11 * 1024 * 1024

_REFUSED = "This request was refused."


def _host_name(header: str) -> str:
    """`localhost:3010` -> `localhost`; `[::1]:8010` -> `[::1]`."""
    value = header.strip().lower()
    if value.startswith("["):
        end = value.find("]")
        return value[: end + 1] if end != -1 else value
    return value.split(":", 1)[0]


def _matches(method: str, path: str, routes) -> bool:
    return any(m == method and p.match(path) for m, p, *_ in routes)


def _has_body(headers: dict[str, list[str]]) -> bool:
    length = headers.get("content-length")
    if length:
        return length[0].strip() not in ("", "0")
    return "transfer-encoding" in headers


def check(method: str, path: str, headers: dict[str, list[str]]) -> tuple[int, str, str] | None:
    """Return (status, code, message) if the request must be refused, else None."""
    settings = get_settings()
    hosts = headers.get("host", [])
    if len(hosts) != 1 or _host_name(hosts[0]) not in settings.allowed_host_list:
        return 403, "host_not_allowed", _REFUSED

    state_changing = method in STATE_CHANGING
    origins = headers.get("origin")
    if origins is not None and (state_changing or path.startswith(STRICT_ORIGIN_PREFIX)):
        origin = origins[0].rstrip("/")
        if origin not in settings.cors_origin_list:
            token = (headers.get("x-workspace-token") or [""])[0].strip()
            extension_ok = (
                state_changing
                and origin.lower().startswith(EXTENSION_SCHEMES)
                and bool(token)
                and _matches(method, path, EXTENSION_ROUTES)
            )
            if not extension_ok:
                return 403, "origin_not_allowed", _REFUSED

    if state_changing and _has_body(headers):
        media = (headers.get("content-type") or [""])[0].split(";", 1)[0].strip().lower()
        if media != "application/json" and not _content_type_exempt(method, path, media, headers):
            return 415, "unsupported_media_type", "Send the request body as application/json."
    if method == "POST" and IMAGE_UPLOAD_ROUTE.match(path):
        length = (headers.get("content-length") or [""])[0].strip()
        if length.isdigit() and int(length) > IMAGE_UPLOAD_MAX_BODY:
            return 413, "image_too_large", "The image is larger than 10 MB. Use a smaller picture."
    return None


def _content_type_exempt(method: str, path: str, media: str, headers) -> bool:
    for m, pattern, allowed in CONTENT_TYPE_EXEMPTIONS:
        if m == method and pattern.match(path):
            if allowed is None:  # hook endpoint: any type, but a token must be sent
                return bool((headers.get("x-workspace-token") or [""])[0].strip())
            return media in allowed
    return False


class RequestGuardMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers: dict[str, list[str]] = {}
        for k, v in scope["headers"]:
            headers.setdefault(k.decode("latin-1").lower(), []).append(v.decode("latin-1"))
        refused = check(scope["method"], scope["path"], headers)
        if refused is None:
            await self.app(scope, receive, send)
            return
        status, code, message = refused
        body = json.dumps({"error": {"code": code, "message": message, "details": None}}).encode()
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
