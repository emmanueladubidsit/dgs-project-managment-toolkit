"""Plain-text safety rules, link rules and the tiny inline markup (ADR 0017). Shared by the
validator and the renderer so both agree on what is allowed."""

import re

LINK_URL = re.compile(
    r"^https://[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?(?::\d{1,5})?"
    r"(?:[/?#][A-Za-z0-9._~:/?#@!$&*+,;=%-]{0,280})?$"
)
SCREEN_LINK = re.compile(r"^#screen:([a-z0-9_-]{1,40})$")

_TAG_LIKE = re.compile(r"<\s*[/A-Za-z!?]")
_HOSTILE = re.compile(
    r"javascript\s*:|vbscript\s*:|data\s*:\s*text|url\s*\(|expression\s*\(|&#", re.I
)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f  ]")
_CONTROL_LINE = re.compile(r"[\x00-\x1f\x7f  ]")

INLINE = re.compile(
    r"\[(?P<label>[^\[\]\n]{1,80})\]\((?P<target>[^()\s]{1,300})\)"
    r"|\*\*(?P<bold>[^*\n]{1,200})\*\*|\*(?P<italic>[^*\n]{1,200})\*"
)


def unsafe_text(value: str, multiline: bool = False) -> str | None:
    """The reason a text value is refused, or None. Text is always plain text: anything that
    looks like a tag, a script or style injection, a control character is rejected."""
    if _TAG_LIKE.search(value):
        return "must be plain text; HTML tags are not accepted"
    if _HOSTILE.search(value):
        return "must be plain text; script, url() and entity sequences are not accepted"
    if (_CONTROL if multiline else _CONTROL_LINE).search(value):
        return "contains control characters" if multiline else "must be a single line of text"
    return None


def check_link(value: str) -> tuple[str, str] | str:
    """-> ('screen', id) | ('url', url) for an accepted link, else the reason it is refused."""
    m = SCREEN_LINK.match(value)
    if m:
        return "screen", m.group(1)
    if LINK_URL.match(value):
        return "url", value
    return "must be '#screen:<id>' of this document or an https:// URL"


def parse_inline(text: str) -> list[tuple[str, str, str | None]]:
    """Split text into ``(kind, text, target)``: kind is plain|bold|italic|link."""
    out: list[tuple[str, str, str | None]] = []
    pos = 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            out.append(("plain", text[pos : m.start()], None))
        if m.group("label") is not None:
            out.append(("link", m.group("label"), m.group("target")))
        elif m.group("bold") is not None:
            out.append(("bold", m.group("bold"), None))
        else:
            out.append(("italic", m.group("italic"), None))
        pos = m.end()
    if pos < len(text):
        out.append(("plain", text[pos:], None))
    return out
