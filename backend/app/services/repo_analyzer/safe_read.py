"""Reading a file the analyzer found in a folder it does not control (ADR 0013, ADR 0015).

A path can be swapped for a symbolic link, or a FIFO or device, between the directory walk and
the read. `read_regular` opens with O_NOFOLLOW (and O_NONBLOCK, so a FIFO cannot block) and
checks on the OPEN descriptor that it is a regular file, so the check and the read are about the
same object. Returns None for anything else; never raises for file-system problems."""

import os
import stat
from pathlib import Path


def read_regular(path: Path | str, max_bytes: int) -> bytes | None:
    """Up to `max_bytes` + 1 bytes of a regular, non-link file; None otherwise."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        return None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            return None
        chunks: list[bytes] = []
        remaining = max_bytes + 1
        while remaining > 0:
            chunk = os.read(fd, min(remaining, 1 << 16))
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)
    except OSError:
        return None
    finally:
        os.close(fd)


def read_text_regular(path: Path | str, max_bytes: int) -> str | None:
    data = read_regular(path, max_bytes)
    return None if data is None else data.decode("utf-8", "replace")
