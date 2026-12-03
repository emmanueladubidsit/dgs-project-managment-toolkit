"""Parsing with tree-sitter. Source is only read as bytes and parsed: it is never executed,
imported or built. Each file has a size cap and a time budget."""

import time
from pathlib import Path

from tree_sitter import Language, Parser, Tree

from app.services.repo_analyzer.safe_read import read_regular

MAX_FILE_BYTES = 512 * 1024
PARSE_BUDGET_SECONDS = 2.0
_CHUNK = 64 * 1024


def read_source(path: Path, max_bytes: int = MAX_FILE_BYTES) -> bytes | None:
    """File bytes, or None when it is a link, too large, unreadable or looks binary."""
    data = read_regular(path, max_bytes)  # O_NOFOLLOW + regular-file check on the open fd
    if data is None:
        return None
    if len(data) > max_bytes or b"\x00" in data[:4096]:
        return None
    return data


def parse_source(
    language: Language, data: bytes, budget_seconds: float = PARSE_BUDGET_SECONDS
) -> Tree | None:
    """Parse within a time budget; None if the budget is exhausted or the parse fails."""
    deadline = time.monotonic() + budget_seconds

    def read(offset: int, _point) -> bytes:
        return data[offset : offset + _CHUNK]

    try:
        return Parser(language).parse(
            read, progress_callback=lambda _o, _e: time.monotonic() > deadline
        )
    except (ValueError, RuntimeError):
        return None
