"""Project facts inserted into generated documents (ADR 0020). Everything that comes from the
project (folder names, file names, labels) is untrusted: it is reduced to one line of printable
text and either escaped for Markdown or put inside an inline code span. Nothing from the project
is ever executed or used as a template."""

import re
import unicodedata

MARKDOWN_SPECIALS = re.compile(r"([\\`*_{}\[\]<>()#|~&!@])")
SPACES = re.compile(r"\s+")


def one_line(value: object, limit: int = 120) -> str:
    """Printable text on one line: control, bidirectional, zero-width and tag characters become
    nothing, every run of white space becomes one space, and the result is cut to `limit`."""
    text = unicodedata.normalize("NFC", str(value))
    kept = []
    for ch in text:
        category = unicodedata.category(ch)
        if category in ("Cc", "Cf", "Cs", "Co", "Cn"):
            kept.append(" " if ch in "\t\r\n\x0b\x0c\x85" else "")
        elif category in ("Zl", "Zp"):
            kept.append(" ")
        else:
            kept.append(ch)
    cleaned = SPACES.sub(" ", "".join(kept)).strip()
    return cleaned[:limit]


def md(value: object, limit: int = 120) -> str:
    """Plain text safe to place in Markdown prose: no markup, links, HTML or line breaks."""
    return MARKDOWN_SPECIALS.sub(r"\\\1", one_line(value, limit))


def code(value: object, limit: int = 160) -> str:
    """An inline code span (a path or file name). Backticks are replaced so the span cannot end
    early, and pipes so a table cell cannot be split."""
    text = (
        one_line(value, limit).replace("`", "'").replace("|", "\u00a6")
    )  # a pipe would split a table cell
    return f"`{text}`" if text else "`(unnamed)`"
