"""Is an AI endpoint on this computer? (ADR 0015)

Decided from the parsed host, never from the start of the text, so `localhost.evil.com`,
`127.0.0.1.evil.com` and `http://127.0.0.1@evil.com` are all remote. Anything that cannot be
parsed with confidence counts as remote."""

import ipaddress
from urllib.parse import urlsplit

_FORBIDDEN = set(" \t\r\n\\\x00")


def endpoint_host(base_url: str | None) -> str | None:
    """The lower-case host an endpoint URL really points to, or None if unusable."""
    if not base_url or not isinstance(base_url, str):
        return None
    raw = base_url.strip()
    if not raw or any(c in _FORBIDDEN or ord(c) < 32 for c in raw):
        return None
    try:
        parts = urlsplit(raw)
        host = parts.hostname
        parts.port  # noqa: B018 — raises ValueError for a malformed port
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"} or not host:
        return None
    return host.lower().rstrip(".")


def is_loopback_host(host: str | None) -> bool:
    if not host:
        return False
    if host == "localhost":
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_loopback


def is_local_endpoint(base_url: str | None) -> bool:
    return is_loopback_host(endpoint_host(base_url))
